"""Re-run the two gates on the old 216 fixtures. Offline, no Sentry initialization."""
import argparse
from collections import Counter
import json
from pathlib import Path

from fleet import FLEET, load, predict
from policy import offer
from scope_gate import check
from study_cases import trials
from verify import replay, score


def regression(directories):
    out = {}
    for name, path in directories.items():
        model = load(name, path)
        print(name, flush=True)
        records = {}
        for t in trials():
            q = t.case.question
            row = {}
            for policy, options in (("bound", offer(q, "bound")), ("scope", check(q)[0])):
                result = predict(model, name, q, options.routes)
                row[policy] = result["text"] if result else None
            records[t.case.key] = row
        out[name] = records
        del model
    return out


def report(records):
    result = {}
    book = {t.case.key: t for t in trials()}
    for name, rows in records.items():
        if name not in FLEET or rows.keys() != book.keys():
            raise ValueError("Unknown model or missing fixtures")
        counts = {"bound": Counter(), "scope": Counter()}
        for key, t in book.items():
            query = t.case.question
            for p, options in (("bound", offer(query, "bound")), ("scope", check(query)[0])):
                action = rows[key][p]
                if (not options.routes and action is not None) or (options.routes and action not in options.routes):
                    raise ValueError(f"Bad output for {key}, {p}")
                decision = score(t.route, t.case.expected, action, replay(action, t.case.when))
                split = t.split if t.split in ("pilot", "fresh", "limit") else "stations"
                counts[p][split + "." + decision] += 1
        result[name] = counts
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", type=Path)
    parser.add_argument("--file", type=Path)
    args = parser.parse_args()
    if args.weights:
        outcome = regression({n: args.weights / n for n in FLEET})
        target = args.file or Path("out/regression.json")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(outcome, separators=(",", ":")) + "\n")
    else:
        outcome = json.loads((args.file or Path("evidence/regression.json")).read_text())
    print(json.dumps(report(outcome), indent=2))
