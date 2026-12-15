"""Run three fixed customer requests per real boarding name on a local MLX checkpoint."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import json
from pathlib import Path
from statistics import median

import sentry_sdk as sdk

from fleet import FLEET, load
from metro_agent import DEFAULT_MODEL, START, ask, network
from tracing import configure, validate

QUESTIONS = (
    ("When is the next train?", "NEXT"),
    ("How much is a ticket?", "FARE"),
    ("How much does parking cost?", "ASK"),
)


def run(name, directory):
    sink = configure(False)
    model = load(name, directory)
    data = network()
    stops = sorted({p["name"] for p in data["platforms"]})
    start = datetime.combine(START, datetime.min.time())
    rows = []
    # One unmeasured initialization query is isolated from the following traces.
    ask(model, name, stops[0], start, QUESTIONS[0][0])
    sdk.flush(timeout=30)
    sink.spans.clear()
    checks = Counter()
    for i, stop in enumerate(stops):
        now = start + timedelta(days=i % 7, minutes=(0, 5, 718, 1439)[i % 4])
        for j in range(3):
            prompt, target = QUESTIONS[(i+j) % 3]
            row = ask(model, name, stop, now, prompt)
            rows.append(row)
            correct = row["action"] == target
            if correct and target == "NEXT":
                departures = row["result"]["departures"]
                expected = {p["id"] for p in data["platforms"] if p["name"] == stop}
                if {d["stop"] for d in departures} != expected:
                    raise AssertionError("Expected a regular boarding per point in this week")
                for d in departures:
                    t = datetime.fromisoformat(d["departure"])
                    if not now <= t <= now + timedelta(hours=6):
                        raise AssertionError("Outside search window")
                checks["directions"] += len(departures)
            elif correct and target == "FARE" and row["result"]["price"] != "1.90 EUR":
                raise AssertionError("Unexpected price")
            elif correct and target == "ASK" and row["result"] is not None:
                raise AssertionError("Unexpected result")
            checks[target + ("_correct" if correct else "_miss")] += 1
    sdk.flush(timeout=30)
    return dict(model=name, stations=len(stops), questions=len(QUESTIONS), runs=len(rows),
                outcomes=checks, local_spans=validate(sink.spans, rows), tokens=sum(r["tokens"] for r in rows),
                median_ms=round(median(r["ms"] for r in rows), 3),
                by_action_ms={a: round(median(r["ms"] for r in rows if r["action"] == a), 3)
                              for a in sorted({r["action"] for r in rows})})


def development(directories=None):
    """Re-score the exploratory selection mix or regenerate with local weights."""
    from metro_agent import preflight
    fixture = Path(__file__).parent / "evidence" / "metro-development.json"
    d = json.loads(fixture.read_text(encoding="utf-8"))
    questions = d["questions"]
    if [preflight(q)[0] for q, _ in questions] != d["local"] or len(questions) != 147:
        raise ValueError("Development preflight changed")
    output = {}
    if directories:
        configure(False)
    for name, recorded in d["replies"].items():
        if directories:
            model = load(name, directories / name)
            predicted = [ask(model, name, "Gare Lille Flandres", datetime(2026, 12, 15), q)["reply"]
                         for q, _ in questions]
            del model
            if predicted != recorded:
                raise ValueError(f"Different development outputs from {name}")
        counts = Counter()
        for (_, target), local, reply in zip(questions, d["local"], recorded, strict=True):
            action = local if local == reply else "ASK"
            group = "control" if target == "ASK" else "service"
            counts[group + ("_right" if target == action else "_missed")] += 1
        output[name] = counts
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", type=Path)
    parser.add_argument("--model", choices=FLEET, default=DEFAULT_MODEL)
    parser.add_argument("--development", action="store_true",
                        help="Score the development mix. With --weights, give the whole fleet root.")
    args = parser.parse_args()
    result = (development(args.weights) if args.development else
              run(args.model, args.weights or Path("out/fleet") / args.model))
    print(json.dumps(result, indent=2))
