"""Verify the new eleven-model morning experiment, including both publication times."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

from audit_kiosk import score as kiosk_score
from audit_rail import (MODELS, MORNING, MORNING_PLAN, REPO, collect, explain, file_for,
                        metrics, rollup)
from rail_board import CREDIT, EVIDENCE, epoch, read
from rail_policy import decode

LOCKED = ("MORNING_PLAN.md", "docs/arrivals.js", "fleet.py", "local_model.py",
          "rail_agent.py", "rail_board.py", "rail_links.py", "rail_policy.py", "rail_score.py",
          "evidence/rail/extra.json", "evidence/checkpoints.json", "routing_study.py")


def check_snapshot(plan):
    """The morning runner came from the dated archive. Two launch files differ from the legacy CLI."""
    assert plan["headSha"] == MORNING_PLAN
    assert plan["databaseId"] == 49705289472 and plan["createdAt"] == "2026-12-16T02:53:00Z"
    assert plan["url"] == REPO + "/actions/runs/49705289472"
    assert plan["conclusion"] == "success" and plan["status"] == "completed"


def check_code():
    root = EVIDENCE.parent.parent

    def frozen(name):
        return subprocess.check_output(["git", "show", MORNING_PLAN + ":" + name], cwd=root)

    for name in LOCKED:
        assert (root / name).read_bytes() == frozen(name), name
    publisher = (root / "publish_board.cjs").read_bytes()
    assert frozen("publish_board.cjs") == publisher.replace(b"/^w[1-6]$/", b"/^[wm][1-6]$/")
    env = (b'        if os.environ.get("NIGHTLINE_RAIL_STUDY") == "morning":\n'
           b'            environment, version = "morning", "5.3"\n')
    tracing = frozen("tracing.py")
    assert tracing.count(env) == 1 and tracing.replace(env, b"") == (root / "tracing.py").read_bytes()


def arrival_status(item, stamp):
    """An independent cut-off calculation in whole seconds. Equality is already too late."""
    a, b = item["facts"]
    rides = item["rides"]
    if any(f["status"] != "observed" for f in (a, b)):
        return None, None
    assert a["left"] < a["reached"] and b["left"] < b["reached"]
    slack = min(rides[0]["dep"], rides[1]["dep"], a["left"], b["left"]) - stamp
    times = [a["reached"], b["reached"]]
    return slack, [t - min(times) for t in times]


def delay_test(rows, offset=0):
    """Counterfactual only. Keep actual arrivals and picks fixed, delay the complete publication."""
    if type(offset) is not int or offset < 0:
        raise ValueError("Delay must be an integer number of seconds at least zero")
    eligible = [row for row in rows if row["slack"] is not None and row["slack"] > offset]
    return dict(all=len(rows), resolved=len(eligible), correct=sum(r["win"] for r in eligible))


def batch(items, full, kiosk, timing):
    proof = full["proof"]
    posted = epoch(proof["createdAt"])
    instant = epoch(kiosk["proof"]["createdAt"])
    assert instant <= posted and proof["headSha"] != kiosk["proof"]["headSha"]
    assert epoch(full["finished"]) <= posted
    assert timing["start_ms"] <= timing["kiosk_ms"] <= timing["full_ms"]
    assert timing["start_ms"] // 1000 <= min(epoch(f["received"]) for f in full["feeds"].values())
    assert 0 < timing["kiosk_elapsed_ms"] <= timing["full_elapsed_ms"]
    assert len(items) == full["count"] == kiosk["count"]
    rows, kiosk_losses, raw = [], [], Counter()
    for item in items:
        margin, losses = arrival_status(item, posted)
        choice = item["controls"]["clock"]
        valid = margin is not None and margin > 0
        assert (item["score"]["status"] == "observed") == valid
        assert item["score"]["loss"] == (losses if valid else None)
        if margin is not None and margin <= 0:
            assert item["score"]["status"] == "late_seal"
        kiosk_ok = margin is not None and margin + posted - instant > 0
        kiosk_losses.append(losses[choice] if kiosk_ok else None)
        win = losses is not None and losses[choice] == 0
        for model, record in item["models"].items():
            assert record["choice"] == choice
            if valid:
                picks = decode(record["labels"])
                raw[model] += all(losses[i] == 0 for i in picks)
        rows.append(dict(key=item["key"], slack=margin, win=win))
    partial = rollup(items)
    assert all(raw[name] == partial["models"][name]["robust"] for name in MODELS)
    policy = partial["policies"]["clock"]
    assert delay_test(rows) == dict(all=policy["all"], resolved=policy["observed"], correct=policy["correct"])
    return dict(start=full["start"], full=proof, kiosk=kiosk["proof"], timing=timing,
                rows=rows, strict=policy, immediate=metrics(kiosk_losses),
                until_start_s=epoch(full["start"]) - posted,
                kiosk_until_start_s=epoch(full["start"]) - instant,
                chats=4 * len(items) * len(MODELS), controls=partial["policies"])


def audit(commits=False, official=None, trace=None):
    receipts = read(EVIDENCE / "morning-timing.json")
    plan = receipts["plan"]
    check_snapshot(plan)
    if commits:
        check_code()
    records, seals = collect(MORNING, commits=commits, official=official)
    kiosk = kiosk_score(MORNING, commits=commits)
    assert set(receipts["timing"]) == set(MORNING)
    assert len({seals[w]["batch"] for w in MORNING}) == len(MORNING)
    batches = {}
    for w in MORNING:
        small, full = kiosk["batches"][w], seals[w]
        assert epoch(plan["createdAt"]) < min(epoch(m["received"]) for m in full["feeds"].values())
        assert small["hashes"]["board"] == full["hashes"]["board"]
        if commits:
            subprocess.run(["git", "merge-base", "--is-ancestor", small["proof"]["headSha"],
                            full["proof"]["headSha"]], check=True, cwd=EVIDENCE.parent.parent)
        batches[w] = batch([row for row in records if row["wave"] == w], full, small, receipts["timing"][w])
        batches[w]["digests"] = dict(board=full["hashes"]["board"], kiosk=small["hashes"]["kiosk"],
                                     picks=full["hashes"]["picks"])
    assert len({b[k]["databaseId"] for b in batches.values() for k in ("full", "kiosk")}) == 12
    if trace:
        return explain(trace, records, seals)
    stats = rollup(records)
    for field in ("all", "observed", "correct", "within60", "seconds"):
        assert sum(b["immediate"][field] for b in batches.values()) == kiosk["total"][field]
        assert sum(b["strict"][field] for b in batches.values()) == stats["policies"]["clock"][field]
    return dict(credit=CREDIT, plan=plan, stats=stats, kiosk=kiosk["total"], batches=batches)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--commits", action="store_true", help="Check source and public projections in a full clone")
    p.add_argument("--records", type=Path, help="Compare with the official 16 December train records")
    p.add_argument("--trace", help="Inspect a single forecast or outcome trace by prefix")
    p.add_argument("--json", action="store_true")
    args = p.parse_args()
    if not __debug__:
        p.error("Run without -O to enable all checks")
    data = audit(args.commits, read(args.records) if args.records else None, args.trace)
    if args.json or args.trace:
        print(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
        return
    print(CREDIT)
    for w, b in data["batches"].items():
        score = b["strict"]
        print(w, b["full"]["createdAt"], f'{score["correct"]}/{score["all"]}',
              b["until_start_s"], "seconds before start", b["full"]["url"])
    print("Immediate kiosk", data["kiosk"])
    for key, value in data["stats"]["policies"].items():
        print(key, value)
    for model, row in data["stats"]["models"].items():
        print(model, "normal", row["normal"]["correct"], "all four", row["robust"])


if __name__ == "__main__":
    main()
