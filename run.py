"""Run the same ten synthetic requests in three versions of a small train agent."""
import argparse
from datetime import datetime
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from uuid import uuid4

import sentry_sdk as sdk

from local_model import LocalModel, ROUTE, SELECT, EXAMPLES
from timetable import (CASES, MODES, FARES, run_tool, evaluate_answer, selector_input)
from tracing import configure, dump, messages, model_call, tool_call, turn, validate


def run_case(model, case, mode, batch):
    started = perf_counter_ns()
    events = []

    def record(op, stage, function, *args):
        tick = perf_counter_ns()
        result = function(*args)
        elapsed = perf_counter_ns() - tick
        events.append(dict(op=op, stage=stage, offset=round((tick - started) / 1e6, 3),
                           ms=round(elapsed / 1e6, 3), **result))
        return result

    with turn(case, mode, batch) as root:
        now = datetime.fromisoformat(case.when)
        route = record("chat", "route", model_call, model, ROUTE,
                       [*EXAMPLES, case.question], "route")
        action = route["text"]
        choice = "INVALID"
        answer = "I could not read the requested route."
        if action in {f"{v} {s}" for v in ("NEXT", "FARE") for s in FARES}:
            result = record("execute_tool", action, tool_call, action, now, mode, run_tool)
            if "cents" in result:
                choice = f"{result['cents']} cents"
                answer = choice
            else:
                rows = result["departures"]
                if mode == "direct":
                    code = rows[0]["train"] if rows else "NONE"
                else:
                    code = record("chat", "select", model_call, model, SELECT,
                                  [selector_input(rows)], "select")["text"]
                choice = evaluate_answer(code, rows)
                if choice == "NONE":
                    answer = "No service in the next six hours."
                elif choice == "INVALID":
                    answer = "Could not validate a train code."
                else:
                    row = next(r for r in rows if r["train"] == choice)
                    answer = f"{choice} departs {row['at'].replace('T', ' ')}."
        tokens = sum(e.get("input", 0) + e.get("output", 0) for e in events)
        # The answer key is consulted only after inference and validation.
        correct = None if case.expected is None else choice == case.expected
        root.set_attributes({
            "gen_ai.output.messages": dump(messages("assistant", answer)),
            "nightline.choice": choice, "nightline.tokens": tokens,
        })
        if correct is not None:
            root.set_attributes({"nightline.expected": case.expected, "nightline.correct": correct})
        trace = root.trace_id
    wall = round((perf_counter_ns() - started) / 1e6, 3)
    return dict(case=case.key, mode=mode, now=case.when, question=case.question,
                expected=case.expected, choice=choice, answer=answer, correct=correct,
                tokens=tokens, ms=wall, events=events, trace=trace)


def main(*, transport=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Local MLX model directory")
    parser.add_argument("--out", type=Path, default=Path("out/run.json"))
    parser.add_argument("--send", action="store_true",
                        help="Explicitly send the synthetic traces to NIGHTLINE_DSN")
    args = parser.parse_args()
    model = LocalModel(args.model)
    model.chat(ROUTE, messages("user", "Next train from Pier?"))  # one unmeasured warm-up
    sink = configure(args.send, transport=transport)
    batch = uuid4().hex[:10]
    results = []
    for i, case in enumerate(CASES):
        # Rotate which variant runs first. Keep each session in chronological order.
        for j in range(len(MODES)):
            mode = MODES[(i + j) % len(MODES)]
            row = run_case(model, case, mode, batch)
            print(f"{case.key:15} {mode:9} {row['choice']:10} {row['tokens']:3} tok "
                  f"{row['ms']:7.2f} ms {'OK' if row['correct'] else 'MISS'}", flush=True)
            results.append(row)
    # A slow connection can outlive the short SDK shutdown window. Even a
    # completed flush is not proof of indexing. Match the trace IDs in Sentry.
    sdk.flush(timeout=135 if args.send else 12)
    if args.send:
        print("Check the remote trace IDs in Sentry for batch", batch)
    else:
        print("Offline SDK envelope checks", validate(sink.spans, results))
    for mode in MODES:
        rows = [r for r in results if r["mode"] == mode]
        print(mode, sum(r["correct"] for r in rows), "correct of", len(rows),
              sum(r["tokens"] for r in rows), "tokens",
              round(median(r["ms"] for r in rows), 2), "ms median")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(dump(results) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
