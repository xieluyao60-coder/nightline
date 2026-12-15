"""An offline, station-bound Lille kiosk. Nothing leaves Sentry's in-memory transport."""
import argparse
from datetime import datetime, timedelta
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns
from uuid import uuid4

import sentry_sdk as sdk

from fleet import FLEET, load
from metro import START, upcoming
from scope_gate import classify, focus, pocket, words
from timetable import Case
from tracing import Memory, configure, dump, messages, model_call, turn

DEFAULT_MODEL = "Qwen2.5-0.5B-Instruct-4bit"
PATH = Path(__file__).parent / "docs" / "metro.json"
HASH = "b6cc312eacdf91526e20a57fe4fc460edac7f5676f78c3bc06b5d24ed98da1a6"
INSTRUCTION = ("Choose NEXT for the next metro departure at this station or FARE for the "
               "price of one ordinary ticket. Choose ASK for everything else. "
               "Answer with exactly one word: NEXT, FARE, or ASK.")
EXAMPLES = ("What is a metro ticket worth?", "FARE", "When can I catch the metro?", "NEXT",
            "What does a taxi cost?", "ASK")
MENU = ("NEXT", "FARE", "ASK")


@lru_cache(maxsize=1)
def network():
    raw = PATH.read_bytes()
    if sha256(raw).hexdigest() != HASH:
        raise ValueError("Wrong metro snapshot")
    return json.loads(raw)


def stop_name(raw):
    names = {p["name"] for p in network()["platforms"]}
    matches = [n for n in names if words(n) == words(raw)]
    if len(matches) != 1:
        raise ValueError("Choose one exact station from --list. Use the question for the service only.")
    return matches[0]


def preflight(question):
    # A physical kiosk has a separate location selector. Unknown place words and
    # extra product qualifiers are grounds for clarification, never a silent fallback.
    if len(question) > 200 or any(ord(c) < 32 for c in question):
        return "ASK", "invalid_input"
    label, reason, _ = classify(words(focus(question)))
    if label == "ASK":
        return label, reason
    text = words(question)
    fillers = set("thanks thank kindly please svp bonjour salut merci here today currently now".split())
    if any(w not in fillers and "w:" + w not in pocket()["weights"] for w in text):
        return "ASK", "check_terms"
    if set(text) & {"from", "at", "near", "between", "return", "where", "day", "prior", "buy", "people"}:
        return "ASK", "check_request"
    return label, "in_scope"


def query(action, station, when):
    data = network()
    day, minute = (when.date() - START).days, when.hour * 60 + when.minute
    if action == "FARE":
        f = data["single"]
        return {"product": f["fare_id"], "price": f["price"] + " " + f["currency_type"]}
    if action != "NEXT":
        raise ValueError("Unknown service")
    result = []
    for p in data["platforms"]:
        if p["name"] != station:
            continue
        hit = upcoming(data, p, day, minute)
        if hit:
            at, head, d, sec = hit
            actual = datetime.combine(START, datetime.min.time()) + timedelta(seconds=at)
            result.append(dict(line=p["line"], destination=data["heads"][head], stop=p["id"],
                               departure=str(actual), service_date=str(START + timedelta(days=d)),
                               service_clock=f"{sec//3600:02}:{sec//60%60:02}:{sec%60:02}"))
    return {"departures": sorted(result, key=lambda x: x["departure"])}


def ask(model, name, station, when, question):
    if type(sdk.get_client().transport) is not Memory:
        raise RuntimeError("Metro traces are restricted to local memory")
    if not 0 <= (when.date() - START).days < 7 or when.second or when.microsecond or when.tzinfo:
        raise ValueError("Select a whole local minute in the week of 15–21 December 2026")
    station = stop_name(station)
    if not question.strip() or len(question) > 200 or any(ord(c) < 32 for c in question):
        raise ValueError("Ask one short question on a single line")
    case = Case("local-query", "local", when.isoformat(timespec="minutes"), question)
    start = perf_counter_ns()
    reply, result, events = None, None, []
    with turn(case, "offline", uuid4().hex[:10]) as root:
        local, reason = preflight(question)
        action, tokens = "ASK", 0
        if local != "ASK":
            system, dialog = INSTRUCTION, [*EXAMPLES, question]
            if FLEET[name]["fold"]:
                dialog[0] = system + "\n\n" + dialog[0]
                system = None
            prediction = model_call(model, system, dialog, "metro_intent", allowed=MENU, name=name)
            reply = prediction["text"]
            tokens = prediction["input"] + prediction["output"]
            events.append({"op": "chat", **prediction})
            if reply == local:
                action = reply
            else:
                reason = "ask_again" if reply == "ASK" else "disagreement"
        if action != "ASK":
            with sdk.start_span(name="execute_tool " + action, attributes={
                "sentry.op": "gen_ai.execute_tool", "gen_ai.operation.name": "execute_tool",
                "gen_ai.agent.name": "Nightline", "gen_ai.tool.name": action,
                "gen_ai.tool.call.arguments": dump(dict(station=station, clock=case.when)),
            }) as tool:
                result = query(action, station, when)
                tool.set_attribute("gen_ai.tool.call.result", dump(result))
            events.append(dict(op="execute_tool", result=result))
        answer = dump(result) if result else "Please choose next metro or single fare at this station."
        root.set_attributes({
            "nightline.model": name, "nightline.local": local, "nightline.gate": reason,
            "nightline.called": bool(result), "nightline.tokens": tokens, "nightline.action": action,
            "gen_ai.output.messages": dump(messages("assistant", answer)),
        })
        trace = root.trace_id
    return dict(trace=trace, station=station, clock=case.when, local=local, reply=reply,
                action=action, reason=reason, result=result, tokens=tokens, events=events,
                ms=round((perf_counter_ns() - start) / 1e6, 3))


def present(row):
    print(row["station"], "·", row["clock"], "CET · published timetable only")
    print("Intent:", row["local"], "| MLX:", row["reply"] or "skipped",
          "| Dispatch:", row["action"], "|", row["reason"])
    if row["action"] == "FARE":
        print("Standard single:", row["result"]["price"])
    elif row["action"] == "NEXT":
        for d in row["result"]["departures"]:
            print(d["departure"], d["line"], "→", d["destination"], "| filed as",
                  d["service_date"], d["service_clock"])
        if not row["result"]["departures"]:
            print("No regular boarding in the next six hours.")
    else:
        print("No lookup. Ask about the next metro or the price of a single ticket at this station.")
    print("Local SDK trace", row["trace"][:8], "·", row["tokens"], "tokens ·", row["ms"], "ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="List the 60 valid boarding names")
    parser.add_argument("--model", choices=FLEET, default=DEFAULT_MODEL)
    parser.add_argument("--weights", type=Path, help="One checkpoint directory, default out/fleet/<model>")
    parser.add_argument("--station", default="4 Cantons Stade Pierre Mauroy")
    parser.add_argument("--when", default="2026-12-15 00:00")
    parser.add_argument("question", nargs="?", default="When is the next train?")
    args = parser.parse_args()
    if args.list:
        print("\n".join(sorted({p["name"] for p in network()["platforms"]})))
    else:
        configure(False)
        selected = stop_name(args.station)
        checkpoint = load(args.model, args.weights or Path("out/fleet") / args.model)
        present(ask(checkpoint, args.model, selected, datetime.fromisoformat(args.when), args.question))
