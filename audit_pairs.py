"""Replay tools and compare verified Sentry paths, using only the standard library."""
import argparse
from collections import Counter
import json
from math import isfinite
from pathlib import Path
import re
from statistics import median

from fleet import FLEET
from pairs import cases
from policy import offer
from scope_gate import check as preflight
from verify import check, replay, score

FILE = Path(__file__).parent / "docs" / "pairs.json"
ARMS = ("bound", "scope")
GOOD = {"correct", "withheld"}
FIELDS = {"trace", "gate", "choice", "action", "reply", "outcome", "input", "output",
          "spans", "ms", "span_ms"}


def audit(data):
    """Verify each record from its input and immutable fixtures, without trusting the labels."""
    check(set(data) == {"models", "batch", "records"} and re.fullmatch(r"[a-f0-9]{10}", data["batch"]),
          "Unexpected batch")
    names = data["models"]
    check(names and len(names) == len(set(names)) and set(names) <= FLEET.keys(), "Bad checkpoints")
    trials = list(cases())
    check(len(data["records"]) == len(trials) == 48, "Incomplete test set")
    ids, spans = set(), set()
    totals = Counter()
    for trial, r in zip(trials, data["records"]):
        case = trial.case
        scope, local, blocker = preflight(case.question)
        expected = dict(key=case.key, pair=trial.phrase, question=case.question, when=case.when,
                        target=trial.route, expected=case.expected, local=local, blocker=blocker)
        check({k: v for k, v in r.items() if k != "runs"} == expected, f"Fixture mismatch {case.key}")
        check(set(r["runs"]) == set(names), "Missing model")
        for name, policies in r["runs"].items():
            check(set(policies) == set(ARMS), "Missing variant")
            for arm, gate in (("bound", offer(case.question, "bound")), ("scope", scope)):
                row = policies[arm]
                where = f"{case.key}/{name}/{arm}"
                check(set(row) == FIELDS and row["gate"] == gate.reason, f"Gate mismatch {where}")
                trace = row["trace"]
                check(re.fullmatch(r"[0-9a-f]{32}", trace) and trace not in ids, "Invalid trace ID")
                ids.add(trace)
                action = row["action"]
                check(action == row["reply"] and (action in gate.routes if gate.routes else action is None),
                      f"Illegal action {where}")
                choice = replay(action, case.when)
                result = score(trial.route, case.expected, action, choice)
                check(row["choice"] == choice and row["outcome"] == result, f"Bad grading {where}")
                required = {"invoke_agent"}
                if action:
                    required.update(("chat", "execute_tool"))
                check(row["spans"].keys() == row["span_ms"].keys() == required, f"Missing span {where}")
                for span in row["spans"].values():
                    check(re.fullmatch(r"[0-9a-f]{16}", span) and span not in spans, "Duplicate span")
                    spans.add(span)
                check(all(isfinite(t) and t >= 0 for t in (row["ms"], *row["span_ms"].values())),
                      "Invalid duration")
                check(all(type(row[k]) is int and (row[k] > 0 if action else row[k] == 0)
                          for k in ("input", "output")) and row["output"] <= 10, "Invalid token count")
                totals.update(required)
                totals[result] += 1
                totals["tokens"] += row["input"] + row["output"]
    return dict(totals)


def verdict(q, name, mode):
    """Two offline controls use the same tool implementation. They have no extra Sentry IDs."""
    run = q["runs"][name]
    if mode in ARMS:
        return run[mode]["outcome"]
    if mode not in ("local", "agree"):
        raise ValueError("Unknown comparison")
    action = q["local"]
    if mode == "agree" and action != run["scope"]["action"]:
        action = None
    return score(q["target"], q["expected"], action, replay(action, q["when"]))


def compare(data):
    reports = {}
    for name in data["models"]:
        rows = data["records"]
        stats, passes = {}, {}
        for mode in (*ARMS, "local", "agree"):
            decisions = [verdict(q, name, mode) for q in rows]
            passes[mode] = {rows[i]["pair"] for i in range(0, len(rows), 2)
                            if decisions[i] == "correct" and decisions[i+1] == "withheld"}
            stat = {k: decisions.count(k) for k in ("correct", "unanswered", "wrong",
                                                    "false_call", "withheld")}
            stat["pairs"] = len(passes[mode])
            if mode in ARMS:
                turns = [q["runs"][name][mode] for q in rows]
                stat.update(tokens=sum(t["input"] + t["output"] for t in turns),
                            median_ms=round(median(t["ms"] for t in turns), 3),
                            calls=sum(t["action"] is not None for t in turns))
            stats[mode] = stat
        stats["gained"] = sorted(passes["scope"] - passes["bound"])
        stats["lost"] = sorted(passes["bound"] - passes["scope"])
        reports[name] = stats
    return reports


def difference(a, b):
    """Find the earliest differing decision, independent of span IDs and elapsed times."""
    if bool(a["action"]) != bool(b["action"]):
        return "opened" if b["action"] else "closed"
    if not a["action"]:
        return "both_held"
    if a["reply"] != b["reply"]:
        return "model_changed"
    if a["choice"] != b["choice"]:
        return "result_changed"
    return "same_route"


def diagnose(data):
    paths, outcomes = Counter(), Counter()
    for q in data["records"]:
        for runs in q["runs"].values():
            before, after = (runs[p] for p in ARMS)
            diff = difference(before, after)
            paths[diff] += 1
            outcomes[f"{diff} {before['outcome']} -> {after['outcome']}"] += 1
    return dict(paths=paths, transitions=outcomes)


def inspect(data, prefix):
    matches = [(q, name) for q in data["records"] for name, arms in q["runs"].items()
               for run in arms.values() if run["trace"].startswith(prefix)]
    check(len(matches) == 1, "Provide a unique trace prefix")
    item, name = matches[0]
    print(name, item["pair"])
    for q in data["records"]:
        if q["pair"] != item["pair"]:
            continue
        print(q["question"], "| expected", q["target"] or "ASK")
        for arm in ARMS:
            t = q["runs"][name][arm]
            print(t["trace"], arm, t["gate"], "->", t["action"] or "no chat", "->",
                  t["choice"], t["outcome"], t["input"] + t["output"], "tokens", t["ms"], "ms")
        print("Difference:", difference(*(q["runs"][name][key] for key in ARMS)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=FILE)
    parser.add_argument("--trace", help="View both sides of the pair for a trace ID prefix")
    parser.add_argument("--json", action="store_true", help="Print the full comparison")
    args = parser.parse_args()
    data = json.loads(args.file.read_text())
    total = audit(data)
    if args.json:
        print(json.dumps(dict(totals=total, by_model=compare(data), **diagnose(data)), indent=2))
    else:
        print("Verified", data["batch"], total)
        if args.trace:
            inspect(data, args.trace)
        else:
            print("Complete pairs out of 24         Bound Scope Local Agree")
            for model, stats in compare(data).items():
                print(f"{model:32}", *(f"{stats[p]['pairs']:4}" for p in (*ARMS, "local", "agree")))
            print(json.dumps(diagnose(data), indent=2))
