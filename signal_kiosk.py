"""Try the final two-tool agent with a private question. No outbound telemetry."""
import argparse
from datetime import datetime
from pathlib import Path

import sentry_sdk as sdk

from fleet import FLEET, load
from routing import serve
from service_context import check
from signal_run import route
from timetable import Case
from tracing import configure, dump, messages, turn, validate


def ask(question, when, name, directory):
    case = Case("local", "kiosk", when, question)
    memory = configure(retest=True)
    model = load(name, directory) if check(question).routes else None
    with turn(case, "signal_v2", "local") as root:
        row = route(model, name, question, contract=check)
        action = row["action"]
        if action:
            result, choice, answer = serve(action, when)
            row["events"].append({"op": "execute_tool", "result": result})
        else:
            choice = "ASK"
            answer = "Please ask for the next train or one standard fare at Pier, Mill or Hill."
        tokens = sum(e.get("input", 0) + e.get("output", 0) for e in row["events"])
        root.set_attributes({
            "gen_ai.output.messages": dump(messages("assistant", answer)),
            "nightline.model": name, "nightline.gate": row["gate"], "nightline.called": bool(action),
            "nightline.proposal": row["reply"] or "ASK", "nightline.revised": row["reply"] != action,
            "nightline.action": action or "ASK", "nightline.choice": choice, "nightline.tokens": tokens,
        })
        trace = root.trace_id
    sdk.flush()
    validate(memory.spans, [dict(trace=trace, tokens=tokens, events=row["events"])])
    return dict(answer=answer, gate=row["gate"], proposal=row["reply"], action=action,
                model_score=row["probe"], text_score=row["text"], margin=row["margin"],
                tokens=tokens, spans=len(memory.spans))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=FLEET, default=next(iter(FLEET)))
    parser.add_argument("--directory", type=Path, help="Default path is out/fleet/MODEL")
    parser.add_argument("--when", default="2026-12-18 00:04")
    parser.add_argument("question", help="One fictional departure or single-fare request")
    args = parser.parse_args()
    try:
        when = datetime.strptime(args.when, "%Y-%m-%d %H:%M")
    except ValueError:
        parser.error("Use YYYY-MM-DD HH:MM on the fictional clock.")
    if when.year in (1, 9999) or not 0 < len(args.question.strip()) <= 300:
        parser.error("Choose a year from 2 to 9998 and a question of 1 to 300 characters.")
    directory = args.directory or Path("out/fleet") / args.model
    row = ask(args.question.strip(), when.isoformat(" ", timespec="minutes"), args.model, directory)
    print(row["answer"])
    print("Local only ·", row["gate"], "·", row["tokens"], "tokens ·", row["spans"], "spans")
    if row["action"]:
        print("Greedy reply", row["proposal"], "→ executed", row["action"])
        print("First step", row["model_score"], "· text", row["text_score"], "· margin", row["margin"])


if __name__ == "__main__":
    main()
