"""Re-score the public receipts with plain Python. No model, SDK or network needed."""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
from math import isfinite
from pathlib import Path
import re
from statistics import median

from policy import POLICIES, ROUTES, offer, rules_only
from study_cases import trials
from timetable import run_tool

DOCS = Path(__file__).with_name("docs")
RECORDING = DOCS / "receipts.json"
HASHES = {
    "receipts.json": "6f8785c5cf488dafa7e607e84313dfc8771e2499f5f1d1887cf4d80ee8eb8fea",
    "examples.json": "396710bd47cd67ca3885c1f795c940568963ee650a60c5d0e84c0f350e28b3cd",
    "lille.json": "f483f44f8ed8ee8c98e699779608c46162ed14e783507b6da6bc7f654adf0edc",
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def replay(action, when):
    """Derive each choice from the actual executed tool, including misroutes."""
    if action is None:
        return "ASK"
    result = run_tool(action, datetime.fromisoformat(when), "direct")
    if "cents" in result:
        return f"{result['cents']} cents"
    return next((r["train"] for r in result["departures"]), "NONE")


def score(target, expected, action, choice):
    if target is None:
        return "withheld" if action is None else "false_call"
    if action is None:
        return "unanswered"
    if (action, choice) != (target, expected):
        return "wrong"
    return "correct"


def audit(data):
    check(set(data) == {"batch", "records"} and re.fullmatch("[0-9a-f]{10}", data["batch"]),
          "Invalid study header")
    bank = {t.case.key: t for t in trials()}
    check(len(bank) == 216 == len(data["records"]), "Wrong question count")
    seen, traces, spans = set(), set(), set()
    totals = Counter()
    for q in data["records"]:
        key = q["key"]
        check(key in bank and key not in seen, f"Unknown or duplicate request {key}")
        seen.add(key)
        t = bank[key]
        check({k: v for k, v in q.items() if k != "turns"} == dict(
            key=key, split=t.split, phrase=t.phrase, question=t.case.question,
            when=t.case.when, target=t.route, expected=t.case.expected,
            rules=rules_only(t.case.question)), f"Fixture mismatch at {key}")
        check(set(q["turns"]) == set(POLICIES), f"Missing policy at {key}")
        for policy, row in q["turns"].items():
            where = f"{key} / {policy}"
            check(set(row) == {"trace", "ms", "gate", "reply", "action", "choice", "outcome",
                               "input", "output", "spans"}, f"Unexpected fields at {where}")
            trace = row["trace"]
            check(re.fullmatch("[0-9a-f]{32}", trace) and trace not in traces,
                  f"Duplicate or invalid trace at {where}")
            traces.add(trace)
            gate = offer(q["question"], policy)
            chat = gate.routes != ()
            reply = row["reply"]
            check(row["gate"] == gate.reason and isfinite(row["ms"]) and row["ms"] >= 0,
                  f"Bad metadata at {where}")
            if chat:
                check(isinstance(reply, str) and (gate.routes is None or reply in gate.routes)
                      and 0 < row["output"] <= 10 and row["input"] > 0, f"Bad generation at {where}")
            else:
                check(reply is None and row["input"] == row["output"] == 0, f"Ghost chat at {where}")
            action = reply if reply in ROUTES else None
            choice = replay(action, q["when"])
            check((action, choice) == (row["action"], row["choice"]), f"Tool mismatch at {where}")
            check(score(t.route, t.case.expected, action, choice) == row["outcome"],
                  f"Wrong grade at {where}")
            ops = {"invoke_agent"}
            if chat:
                ops.add("chat")
            if action:
                ops.add("execute_tool")
                totals[action.split()[0]] += 1
            check(set(row["spans"]) == ops, f"Incomplete trace at {where}")
            for sid in row["spans"].values():
                check(re.fullmatch("[0-9a-f]{16}", sid) and sid not in spans,
                      f"Duplicate or invalid span at {where}")
                spans.add(sid)
            totals.update(ops)
            totals["tokens"] += row["input"] + row["output"]
    return totals


def report(rows):
    for split in ("pilot", "fresh", "controls", "limit"):
        questions = [q for q in rows if q["split"] == split or
                     (split == "controls" and q["split"] in ("absent", "either", "unknown"))]
        for p in (*POLICIES, "rules"):
            if p == "rules":
                counts = Counter(score(q["target"], q["expected"], q[p], replay(q[p], q["when"]))
                                 for q in questions)
                print(split, p, dict(counts))
                continue
            group = [q["turns"][p] for q in questions]
            print(split, p, dict(Counter(r["outcome"] for r in group)),
                  sum("chat" in r["spans"] for r in group), "chats",
                  sum("execute_tool" in r["spans"] for r in group), "tools",
                  sum(r["input"] + r["output"] for r in group), "tokens",
                  f'{median(r["ms"] for r in group):.3f} ms median')


def inspect(rows, prefix):
    matches = [(q, p) for q in rows for p, r in q["turns"].items() if r["trace"].startswith(prefix)]
    check(len(matches) == 1, "Supply an unambiguous trace prefix")
    q, requested = matches[0]
    print(q["key"], q["when"], q["question"])
    print("Expected", q["target"] or "ASK", "→", q["expected"] or "no tool")
    for p, r in q["turns"].items():
        print("*" if p == requested else " ", p, r["trace"], r["gate"],
              repr(r["reply"]), "→", r["choice"], r["outcome"])
        print("  ", " · ".join(f"{op} {sid}" for op, sid in r["spans"].items()))


def unanswered_pilot(rows):
    """Reconstruct the no-tool query from span presence, before inspecting the grades."""
    selected = [(q["key"], q["turns"]["free"]) for q in rows if q["split"] == "pilot"
                and "execute_tool" not in q["turns"]["free"]["spans"]]
    return sorted(selected, key=lambda item: item[1]["trace"])


def show_misses(rows):
    grouped = Counter((bool(r["spans"].get("execute_tool")), r["outcome"])
                      for q in rows for r in q["turns"].values())
    for (called, outcome), count in sorted(grouped.items()):
        print("called" if called else "no call", outcome, count, sep="  ")
    missed = unanswered_pilot(rows)
    for key, row in missed:
        print(row["trace"], key, repr(row["reply"]), row["input"] + row["output"], "tokens")
    print("Free pilot", len(missed), "unanswered,",
          sum(r["input"] + r["output"] for _, r in missed), "tokens")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=RECORDING, help="A local routing study JSON")
    view = parser.add_mutually_exclusive_group()
    view.add_argument("--trace", help="Show one request and its sibling policies by trace prefix")
    view.add_argument("--misses", action="store_true", help="Print the 14 unanswered pilot receipts")
    args = parser.parse_args()
    if args.file.resolve() == RECORDING.resolve():
        for filename, expected in HASHES.items():
            check(hashlib.sha256((DOCS / filename).read_bytes()).hexdigest() == expected,
                  f"Published file changed {filename}")
    data = json.loads(args.file.read_text(encoding="utf-8"))
    print("Checked batch", data["batch"], dict(audit(data)))
    if args.trace:
        inspect(data["records"], args.trace)
    elif args.misses:
        show_misses(data["records"])
    else:
        report(data["records"])


if __name__ == "__main__":
    main()
