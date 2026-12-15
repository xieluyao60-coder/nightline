"""Recompute every final decision, tool result and strict paired score offline."""
import argparse
from collections import Counter
import json
from math import ceil, isfinite
from pathlib import Path
import re
from statistics import median

from audit_pairs import FIELDS
from fleet import FLEET
from readout import project, weights
from scope_gate import check as scope
from signal_bank import cases
from signal_gate import check as signal, choose
from verify import check, replay, score

ROOT = Path(__file__).parent
FILE = ROOT / "docs" / "signal.json"
VECTORS = ROOT / "evidence" / "vectors.json"
ARMS = ("scope", "signal")
MODES = (*ARMS, "raw", "probe", "text")
MEASURES = ("correct", "wrong", "unanswered", "withheld", "false_call")


def audit(data, vectors, *, bank=None, contract=signal):
    check(set(data) == {"models", "batch", "records"} and re.fullmatch("[0-9a-f]{10}", data["batch"]),
          "Invalid batch")
    names = data["models"]
    check(names and len(names) == len(set(names)) and set(names) <= FLEET.keys(), "Bad checkpoints")
    questions = cases() if bank is None else list(bank)
    check(len(data["records"]) == len(questions), "Unexpected number of cases")
    counts, traces, spans, needed = Counter(), set(), set(), set()
    for trial, q in zip(questions, data["records"]):
        c = trial.case
        identity = dict(key=c.key, pair=trial.phrase, question=c.question, when=c.when,
                        target=trial.route, expected=c.expected)
        check({k: v for k, v in q.items() if k != "runs"} == identity, "Wrong input or key")
        check(set(q["runs"]) == set(names), "Wrong models")
        gates = {"scope": scope(c.question)[0], "signal": contract(c.question)}
        for name, results in q["runs"].items():
            check(set(results) == set(ARMS), "Missing arm")
            for arm, row in results.items():
                gate = gates[arm]
                fields = FIELDS if arm == "scope" else FIELDS | {"text", "probe", "margin"}
                check(row.keys() == fields and gate.reason == row["gate"], "Gate or schema mismatch")
                key = row["trace"]
                check(re.fullmatch("[0-9a-f]{32}", key) and key not in traces, "Invalid trace")
                traces.add(key)
                raw = row["reply"]
                check(raw in gate.routes if gate.routes else raw is None, "Illegal proposed action")
                action = raw
                if arm == "signal":
                    probe = margin = None
                    if raw:
                        needed.add(key)
                        check(key in vectors and all(isfinite(x) for x in vectors[key]), "Missing features")
                        probe = round(project(vectors[key], weights()[name]), 6)
                        action, margin = choose(gate, raw, probe)
                    check((row["text"], row["probe"], row["margin"]) == (gate.text, probe, margin),
                          "Invalid signed scores")
                choice = replay(action, c.when)
                verdict = score(trial.route, c.expected, action, choice)
                check((row["action"], row["choice"], row["outcome"]) == (action, choice, verdict),
                      "Incorrect execution or score")
                required = {"invoke_agent", "chat", "execute_tool"} if action else {"invoke_agent"}
                check(row["spans"].keys() == row["span_ms"].keys() == required, "Wrong span set")
                for span in row["spans"].values():
                    check(re.fullmatch("[0-9a-f]{16}", span) and span not in spans, "Bad span")
                    spans.add(span)
                check(all(isfinite(ms) and ms >= 0 for ms in (row["ms"], *row["span_ms"].values())),
                      "Bad timing")
                check(all(type(row[k]) is int and (row[k] > 0 if action else row[k] == 0)
                          for k in ("input", "output")) and row["output"] <= 10, "Bad token count")
                counts.update(required)
                counts["tokens"] += row["input"] + row["output"]
            if all(r["action"] for r in results.values()):
                counts["both_called"] += 1
                if any(results["signal"][k] != results["scope"][k] for k in ("reply", "input", "output")):
                    counts["raw_mismatch"] += 1
    check(needed == vectors.keys(), "Orphan feature vectors")
    return dict(counts)


def verdict(q, name, mode):
    if mode in ARMS:
        return q["runs"][name][mode]["outcome"]
    if mode not in MODES:
        raise ValueError("Unknown control")
    row = q["runs"][name]["signal"]
    action = row["reply"]
    if action and mode != "raw" and row[mode]:
        action = ("NEXT " if row[mode] > 0 else "FARE ") + action.split()[1]
    if action and mode == "text" and not row["text"]:
        action = None
    return score(q["target"], q["expected"], action, replay(action, q["when"]))


def stats(turns):
    calls = [r for r in turns if r["action"]]
    times = sorted(r["ms"] for r in turns)
    return dict(calls=len(calls), tokens=sum(r["input"] + r["output"] for r in turns),
                input=sum(r["input"] for r in turns), output=sum(r["output"] for r in turns),
                median_ms=round(median(times), 3), p95_ms=times[ceil(.95 * len(times)) - 1],
                called_median_ms=round(median(r["ms"] for r in calls), 3) if calls else None)


def compare(data):
    rows, names = data["records"], data["models"]
    by_model, all_pairs, per_family = {}, {}, {}
    for name in names:
        result = {}
        for mode in MODES:
            outcomes = [verdict(q, name, mode) for q in rows]
            passed = {rows[i]["pair"] for i in range(0, len(rows), 2)
                      if outcomes[i:i+2] == ["correct", "withheld"]}
            all_pairs[name, mode] = passed
            result[mode] = {k: outcomes.count(k) for k in MEASURES}
            result[mode].update(pairs=len(passed))
            if mode in ARMS:
                result[mode].update(stats([q["runs"][name][mode] for q in rows]))
        result["gained"] = sorted(all_pairs[name, "signal"] - all_pairs[name, "scope"])
        result["lost"] = sorted(all_pairs[name, "scope"] - all_pairs[name, "signal"])
        by_model[name] = result

    totals = {}
    for mode in MODES:
        totals[mode] = {k: sum(r[mode][k] for r in by_model.values()) for k in (*MEASURES, "pairs")}
        totals[mode]["unanimous"] = len(set.intersection(*(all_pairs[n, mode] for n in names)))
        if mode in ARMS:
            totals[mode].update(stats([q["runs"][n][mode] for q in rows for n in names]))
    for q in rows[::2]:
        key = q["pair"]
        family = key.split("-")[0]
        part = per_family.setdefault(family, Counter())
        part["possible"] += len(names)
        for mode in MODES:
            part[mode] += sum(key in all_pairs[n, mode] for n in names)

    transitions, revisions = Counter(), Counter()
    for n in names:
        for q in rows[::2]:
            p = q["pair"]
            old, new = (p in all_pairs[n, arm] for arm in ARMS)
            transitions[("kept" if old else "gained") if new else ("lost" if old else "failed")] += 1
        for q in rows:
            row = q["runs"][n]["signal"]
            if row["reply"] != row["action"]:
                revisions[verdict(q, n, "raw") + " -> " + row["outcome"]] += 1
    return dict(possible=len(names) * len(rows) // 2, totals=totals, by_model=by_model,
                families=per_family, transitions=transitions, revisions=revisions)


def inspect(data, prefix):
    found = [(q["pair"], name) for q in data["records"] for name, arms in q["runs"].items()
             for row in arms.values() if row["trace"].startswith(prefix)]
    check(len(found) == 1, "Provide a unique trace prefix")
    pair, name = found[0]
    print(name, pair)
    for q in data["records"]:
        if q["pair"] != pair:
            continue
        print(q["question"], "expected", q["target"] or "no call", q["expected"] or "")
        for arm, r in q["runs"][name].items():
            print(" ", arm, r["trace"], r["gate"], r["reply"] or "-", "->", r["action"] or "-",
                  r["choice"], r["outcome"], r["input"] + r["output"], "tokens", r["ms"], "ms")
            if arm == "signal" and r["action"]:
                print("    first-step", r["probe"], "text", r["text"], "margin", r["margin"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, help="A local replay with signal.json and vectors.json")
    parser.add_argument("--development", action="store_true", help="Use the 24 older pairs")
    parser.add_argument("--trace")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    bank = None
    if args.development:
        from pairs import cases as dev
        bank = dev()
    files = (args.dir / "signal.json", args.dir / "vectors.json") if args.dir else (FILE, VECTORS)
    data, vectors = (json.loads(f.read_text()) for f in files)
    ledger = audit(data, vectors, bank=bank)
    report = compare(data)
    if args.json:
        print(json.dumps(dict(ledger=ledger, **report), indent=2))
        return
    print("Checked", data["batch"], ledger)
    for mode, totals in report["totals"].items():
        print(mode, totals["pairs"], "/", report["possible"], "pairs.", totals["unanimous"],
              "/", len(data["records"]) // 2, "passed on every checkpoint")
    print("Transitions", dict(report["transitions"]), "Revisions", dict(report["revisions"]))
    if args.trace:
        inspect(data, args.trace)


if __name__ == "__main__":
    main()
