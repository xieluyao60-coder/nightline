"""Offline three-way audit. Recompute every gate, signed score, action and tool answer."""
import argparse
from collections import Counter
import json
from pathlib import Path

import audit_signal
from retest_bank import cases, rotate
from service_context import check as final
from signal_bank import cases as first
from signal_gate import check as initial
from verify import check

ROOT = Path(__file__).parent
FILE = ROOT / "docs" / "retest.json"
VECTORS = ROOT / "evidence" / "retest_vectors.json"
ARMS = ("scope", "signal", "signal_v2")


def lens(data, candidate):
    """Reuse the first experiment's exact two-arm verifier with the selected gate."""
    rows = [dict(q, runs={n: {"scope": r["scope"], "signal": r[candidate]}
                          for n, r in q["runs"].items()}) for q in data["records"]]
    return dict(data, records=rows)


def audit(data, vectors, *, bank=None):
    bank = cases() if bank is None else list(bank)
    ledger, tools, seen, traces, features = Counter(), Counter(), set(), set(), set()
    for q in data["records"]:
        for name, runs in q["runs"].items():
            check(runs.keys() == set(ARMS), "Missing policy")
            active = []
            for arm, row in runs.items():
                key = row["trace"]
                check(key not in traces, "Trace reused")
                traces.add(key)
                for op, span in row["spans"].items():
                    check(span not in seen, "Span reused")
                    seen.add(span)
                    ledger[op] += 1
                ledger["tokens"] += row["input"] + row["output"]
                if row["action"]:
                    tools[row["action"].split()[0]] += 1
                    active.append((row["reply"], row["input"], row["output"]))
                    if arm != "scope":
                        features.add(key)
            if len(active) > 1:
                ledger["shared_calls"] += 1
                if len(set(active)) != 1:
                    ledger["raw_mismatch"] += 1
            a, b = runs["signal"], runs["signal_v2"]
            if a["action"] and b["action"]:
                ledger["shared_readouts"] += 1
                if vectors.get(a["trace"]) != vectors.get(b["trace"]):
                    ledger["vector_mismatch"] += 1
    check(features == vectors.keys(), "Projection coverage differs from actual calls")
    for candidate, gate in (("signal", initial), ("signal_v2", final)):
        view = lens(data, candidate)
        subset = {r["trace"]: vectors[r["trace"]] for q in data["records"]
                  for arms in q["runs"].values() for r in (arms[candidate],) if r["action"]}
        audit_signal.audit(view, subset, bank=bank, contract=gate)
    return dict(ledger, **tools)


def transitions(data, before, after):
    result = Counter()
    for q, control in zip(data["records"][::2], data["records"][1::2]):
        for name in data["models"]:
            a, b = [q["runs"][name][arm]["outcome"] == "correct" and
                    control["runs"][name][arm]["outcome"] == "withheld" for arm in (before, after)]
            result[("kept" if a else "gained") if b else ("lost" if a else "failed")] += 1
    return dict(result)


def compare(data):
    previous, current = (audit_signal.compare(lens(data, arm)) for arm in ARMS[1:])

    def scores(old, new):
        return {"scope": old["scope"], "signal": old["signal"], "signal_v2": new["signal"],
                **{k: new[k] for k in ("raw", "probe", "text")}}

    def group(key):
        return {k: scores(previous[key][k], current[key][k]) for k in current[key]}
    return dict(possible=current["possible"], totals=scores(previous["totals"], current["totals"]),
                by_model=group("by_model"), families=group("families"),
                transitions={arm: transitions(data, arm, "signal_v2") for arm in ARMS[:2]},
                revisions=current["revisions"])


def inspect(data, prefix):
    items = [(q["pair"], name) for q in data["records"] for name, results in q["runs"].items()
             for r in results.values() if r["trace"].startswith(prefix)]
    check(len(items) == 1, "Provide a unique trace prefix")
    pair, name = items[0]
    print(name, pair)
    for q in data["records"]:
        if q["pair"] != pair:
            continue
        print(q["question"], "expected", q["target"] or "no call", q["expected"] or "")
        for arm, r in q["runs"][name].items():
            print(" ", arm, r["trace"], r["gate"], r["reply"] or "-", "->", r["action"] or "-",
                  r["choice"], r["outcome"], r["input"] + r["output"], "tokens", r["ms"], "ms")
            if arm != "scope" and r["action"]:
                print("    first-step", r["probe"], "text", r["text"], "margin", r["margin"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, help="Local replay folder")
    parser.add_argument("--development", action="store_true", help="Use the first set of 72 pairs")
    parser.add_argument("--rotation", choices=(0, 1, 2), type=int, default=0)
    parser.add_argument("--trace")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    files = (args.dir / FILE.name, args.dir / VECTORS.name) if args.dir else (FILE, VECTORS)
    data, vectors = (json.loads(path.read_text()) for path in files)
    bank = first() if args.development else cases()
    if args.rotation:
        bank = list(rotate(bank, args.rotation))
    ledger = audit(data, vectors, bank=bank)
    report = compare(data)
    if args.json:
        print(json.dumps(dict(ledger=ledger, **report), indent=2))
        return
    print("Checked", data["batch"], ledger)
    for mode, totals in report["totals"].items():
        possible = report["possible"]
        print(mode, totals["pairs"], "/", possible, f"({totals['pairs']/possible:.1%})",
              totals["unanimous"], "/", len(bank) // 2, "passed on every checkpoint")
    print("Transitions", report["transitions"])
    print("Revisions", dict(report["revisions"]))
    if args.trace:
        inspect(data, args.trace)


if __name__ == "__main__":
    main()
