"""Trace the same synthetic request on each side of a single gate change."""
import argparse
from collections import defaultdict
from dataclasses import replace
import json
from pathlib import Path
from time import perf_counter_ns
from uuid import uuid4

import sentry_sdk as sdk
from sentry_sdk.transport import Http2Transport

from fleet import FLEET, load, prompt
from pairs import cases
from policy import offer
from routing import grade, serve
from routing_study import Capture, receipt
from scope_gate import check, pocket
from tracing import configure, dump, messages, model_call, turn, validate

ARMS = ("bound", "scope")


def execute(model, name, trial, variant, batch):
    # The model gets no metadata. The session identifies the two contrasting requests
    # per model and policy in Conversations. No prior answers enter the prompt.
    case = replace(trial.case, session=name + "-" + trial.phrase)
    start = perf_counter_ns()
    events = []
    with turn(case, variant, batch) as root:
        if variant == "bound":
            options, suggestion, blocker = offer(case.question, variant), None, ""
        elif variant == "scope":
            options, suggestion, blocker = check(case.question)
        else:
            raise ValueError("Unknown variant")
        action = None
        if options.routes:
            system, dialog = prompt(name, case.question)
            prediction = model_call(model, system, dialog, "route", allowed=options.routes, name=name)
            action = prediction["text"]
            if action not in options.routes:
                raise ValueError("Invalid constrained output")
            events.append({"op": "chat", **prediction})
            result, choice, answer = serve(action, case.when)
            events.append({"op": "execute_tool", "result": result})
        else:
            choice = "ASK"
            answer = "No lookup. I can check one station for the next departure or a single fare."
        # Evaluation starts only after the agent has returned or explicitly abstained.
        outcome = grade(action, choice, trial)
        stage = {"unanswered": "blocked", "false_call": "admitted", "wrong": "route"}.get(outcome, "ok")
        tokens = sum(e.get("input", 0) + e.get("output", 0) for e in events)
        root.set_attributes({
            "gen_ai.output.messages": dump(messages("assistant", answer)),
            "nightline.batch": batch, "nightline.pair": trial.phrase, "nightline.model": name,
            "nightline.gate": options.reason, "nightline.called": bool(action),
            "nightline.action": action or "ASK", "nightline.choice": choice,
            "nightline.tokens": tokens, "nightline.outcome": outcome, "nightline.fault": stage,
            "nightline.split": trial.split, "nightline.expected": trial.route or "ASK",
        })
        if variant == "scope":
            root.set_attributes({"nightline.local": suggestion or "ASK",
                                 "nightline.blocker": blocker or "none"})
        trace = root.trace_id
    elapsed = round((perf_counter_ns() - start) / 1e6, 3)
    return dict(trace=trace, case=case.key, model=name, policy=variant, ms=elapsed,
                gate=options.reason, reply=action, action=action, choice=choice,
                outcome=outcome, tokens=tokens, events=events)


def pack(rows, spans, questions, names, batch):
    """Keep the IDs and durations from actual SDK payloads. No secret transport headers."""
    by_trace = defaultdict(list)
    for s in spans:
        by_trace[s["trace_id"]].append(s)
    count = len(questions) * len(names) * 2
    index = {(row["case"], row["model"], row["policy"]): row for row in rows}
    if len(rows) != count or len(index) != count or len(by_trace) != count:
        raise ValueError("Incomplete capture")
    records = []
    for t in questions:
        c = t.case
        runs = {}
        for name in names:
            runs[name] = {}
            for variant in ARMS:
                row = index[c.key, name, variant]
                group = by_trace[row["trace"]]
                record = receipt(row, group)
                elapsed = {}
                for s in group:
                    a = {k: v["value"] for k, v in s["attributes"].items()}
                    operation = a["gen_ai.operation.name"]
                    elapsed[operation] = round((s["end_timestamp"] - s["start_timestamp"]) * 1000, 3)
                    if operation == "chat":
                        if a["gen_ai.request.model"] != name or a["gen_ai.response.model"] != name:
                            raise ValueError("Model attribution mismatch")
                        expected = row["events"][0]["dialog"]
                        if json.loads(a["gen_ai.input.messages"]) != expected:
                            raise ValueError("Prompt mismatch")
                    if operation == "invoke_agent":
                        for field, value in (("model", name), ("pair", t.phrase), ("batch", batch),
                                             ("variant", variant), ("split", t.split)):
                            if a["nightline." + field] != value:
                                raise ValueError(f"Wrong {field} in root")
                record["span_ms"] = elapsed
                runs[name][variant] = record
        _, local, blocker = check(c.question)
        records.append(dict(key=c.key, pair=t.phrase, question=c.question, when=c.when,
                            target=t.route, expected=c.expected, local=local, blocker=blocker, runs=runs))
    return dict(batch=batch, models=list(names), records=records)


def run(directories, send=False):
    batch = uuid4().hex[:10]
    questions = list(cases())
    pocket()  # one cold read outside the timing measurement
    rows = []
    configure(send, transport=Capture, pairs=True)
    capture = sdk.get_client().transport
    for name, directory in directories.items():
        print("Measuring", name, flush=True)
        model = load(name, directory)
        # Rotate the first policy per pair and alternate within each pair.
        for i, trial in enumerate(questions):
            for j in range(2):
                variant = ARMS[(i + i // 2 + j) % 2]
                rows.append(execute(model, name, trial, variant, batch))
        del model
    sdk.flush(timeout=30)
    print("SDK spans", validate(capture.spans, rows))
    return pack(rows, capture.spans, questions, directories, batch), capture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", type=Path, default=Path("out/fleet"))
    parser.add_argument("--model", choices=FLEET, action="append", help="Default: all checkpoints")
    parser.add_argument("--out", type=Path, default=Path("out/pairs.json"))
    parser.add_argument("--send", action="store_true", help="Send synthetic pairs to NIGHTLINE_DSN")
    args = parser.parse_args()
    dirs = {n: args.weights / n for n in args.model or FLEET}
    data, capture = run(dirs, args.send)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(dump(data) + "\n")
    print("Batch", data["batch"], "saved to", args.out)
    if args.send:
        sender = Http2Transport(capture.options)
        for envelope in capture.envelopes:
            sender.capture_envelope(envelope)
            sender.flush(timeout=60)
        print("Check Explore for this batch. SDK flush alone does not confirm indexing.")


if __name__ == "__main__":
    main()
