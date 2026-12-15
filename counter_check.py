"""Score the portable kiosk and audit its separate, in-memory MLX comparison."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from uuid import uuid4

import audit_signal
import counter
from fleet import FLEET
from retest_bank import cases as second, prior
from signal_bank import ROOT, cases as first, parse, template

KEY = ROOT / "counter_cases.json"
EVIDENCE = ROOT / "evidence" / "counter"
ARMS = ("scope", "counter_mlx")


def cases():
    bank = parse(json.loads(KEY.read_text()))
    used = prior() | {template(t.case.question) for t in second()}
    if used.intersection(template(t.case.question) for t in bank):
        raise ValueError("Unexpected overlap with the earlier tests")
    return bank


def portable(bank):
    rows = []
    for t in bank:
        start = perf_counter_ns()
        row = counter.ask(t.case.question, t.case.when)
        ms = (perf_counter_ns() - start) / 1e6
        ok = (row["action"], row["choice"]) == (t.route, t.case.expected or "ASK")
        rows.append(dict(key=t.case.key, **row, ok=ok, ms=round(ms, 6)))
    return rows


def summarize(rows):
    passes = sum(a["ok"] and b["ok"] for a, b in zip(rows[::2], rows[1::2]))
    times = [r["ms"] for r in rows]
    return dict(pairs=passes, possible=len(rows)//2, median_ms=round(median(times), 4),
                correct=sum(r["ok"] for r in rows[::2]), withheld=sum(r["ok"] for r in rows[1::2]),
                errors=[r["key"] for r in rows if not r["ok"]])


def run(directories, bank, out):
    """Capture actual responses without the possibility of an external flush."""
    import sentry_sdk as sdk
    from fleet import load
    from pair_run import execute as baseline
    from readout import weights
    from signal_run import execute, pack
    from tracing import configure, dump, validate
    memory = configure()
    batch = uuid4().hex[:10]
    weights()
    rows = []
    for k, (name, directory) in enumerate(directories.items()):
        model = load(name, directory)
        print("Measuring", name, flush=True)
        for i, trial in enumerate(bank):
            for j in range(2):
                if (i + i // 2 + j + k) % 2:
                    rows.append(execute(model, name, trial, batch, variant="counter_mlx",
                                        contract=counter.check))
                else:
                    rows.append(baseline(model, name, trial, "scope", batch))
        del model
    sdk.flush(timeout=30)
    print(validate(memory.spans, rows))
    data, vectors = pack(rows, memory.spans, bank, directories, batch, arms=ARMS)
    out.mkdir(parents=True, exist_ok=True)
    (out / "runs.json").write_text(dump(data) + "\n")
    (out / "vectors.json").write_text(dump(vectors) + "\n")


def audit(directory, bank):
    data = json.loads((directory / "runs.json").read_text())
    vectors = json.loads((directory / "vectors.json").read_text())
    for q in data["records"]:
        for runs in q["runs"].values():
            if set(runs) != set(ARMS):
                raise ValueError("Missing scope or local comparison")
            runs["signal"] = runs.pop("counter_mlx")
    ledger = audit_signal.audit(data, vectors, bank=bank, contract=counter.check)
    return dict(ledger=ledger, **audit_signal.compare(data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=EVIDENCE)
    parser.add_argument("--generate", action="store_true", help="Run the local MLX comparison")
    parser.add_argument("--text-only", action="store_true", help="Only run the portable lookup")
    parser.add_argument("--development", choices=["a", "b"])
    parser.add_argument("--json", action="store_true")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--paths", type=Path)
    source.add_argument("--weights", type=Path, default=Path("out/fleet"))
    args = parser.parse_args()
    bank = {"a": first, "b": second, None: cases}[args.development]()
    rows = portable(bank)
    report = {"counter": summarize(rows)}
    if args.generate:
        if args.dir.resolve() == EVIDENCE.resolve():
            parser.error("Use --dir out/counter to preserve the published comparison")
        paths = json.loads(args.paths.read_text()) if args.paths else {}
        run({n: Path(paths.get(n, args.weights / n)) for n in FLEET}, bank, args.dir)
    if not args.text_only:
        report["offline"] = audit(args.dir, bank)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("Portable policy", report["counter"])
        if "offline" in report:
            print("In-memory SDK", report["offline"]["ledger"])
            for k, v in report["offline"]["totals"].items():
                print("counter_mlx" if k == "signal" else k, v["pairs"], "of", report["offline"]["possible"])


if __name__ == "__main__":
    main()
