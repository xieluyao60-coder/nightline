"""Offline replay and public-timestamp checks for the separate evening comparison."""
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
import argparse
import json
import math
import subprocess

from answer_policy import scores
from audit_rail import REPO, digest, file_for, valid_hash
from evening_policy import EVENING, MODEL, TASKS, offer, readout, responds, sequence, tag
from rail_board import API, CREDIT, EVIDENCE, NAMES, ROUTES, board_url, cases, epoch, pair, read
from rail_policy import rules, timetable
from rail_score import join, settle

FROZEN = ("evening_policy.py", "evening_agent.py", "EVENING_PLAN.md", "answer_agent.py",
          "answer_policy.py", "rail_agent.py", "rail_board.py", "rail_policy.py", "rail_score.py",
          "tracing.py", "local_model.py", "fleet.py", "evidence/checkpoints.json")


def board_check(board):
    w = board["wave"]
    assert board["start"] == EVENING[w] and board["credit"] == CREDIT
    start = epoch(board["start"])
    assert set(board["feeds"]) == set(NAMES)
    for station, f in board["feeds"].items():
        assert f["url"] == board_url(station, 80, 4) and valid_hash(f["sha256"], 64)
        assert -2 <= epoch(f["received"]) - epoch(f["served"]) <= 100
        assert epoch(f["received"]) < start - 60
    assert len({r["id"] for r in board["offers"]}) == len(board["offers"])
    for r in board["offers"]:
        assert set(r) == set("id origin stop date number line version leave reach dep arr etd eta".split())
        assert (r["origin"], r["stop"]) in ROUTES and 0 <= r["leave"] < r["reach"]
        assert start <= r["dep"] < start + 2700 and r["dep"] < r["arr"]
        assert (r["etd"] or r["dep"]) < (r["eta"] or r["arr"])
    assert board["races"] and board["races"] == pair(board["offers"], start, w)


def check_run(row, table, index):
    assert valid_hash(row["trace"], 32) and valid_hash(row["root"], 16)
    assert row["ms"] > 0 and row["spans"]["agent"][0] == row["root"]
    assert list(row["replies"]) == [tag(t, v) for t, v in sequence(index)]
    assert set(row["spans"]) == {"agent", "BOARD", "MATCH", *row["replies"]}
    assert len({s[0] for s in row["spans"].values()}) == 15
    assert all(valid_hash(sid, 16) and ms >= 0 for sid, ms in row["spans"].values())
    tokens = 0
    for task, v in sequence(index):
        raw = row["replies"][tag(task, v)]
        _, _, options = offer(task, table, v)
        assert raw["text"] in options and raw["finish"] in ("stop", "length")
        x, y = raw["usage"]
        assert x > 0 and 0 < y <= 10
        tokens += x + y
        margin = raw["margin"]
        if task == "original":
            assert margin is None
        else:
            assert (margin is None) == (options[0] == options[1])
            assert margin is None or math.isfinite(margin)
            if margin:
                assert raw["text"] == options[int(margin < 0)]
    assert row["tokens"] == tokens
    assert row["picks"] == readout(table, row["replies"])


def check_picks(board, predictions):
    board_check(board)
    w = board["wave"]
    assert predictions["wave"] == w and predictions["model"] == MODEL
    assert predictions["source"] == digest(file_for(w, "board")) and valid_hash(predictions["batch"], 10)
    assert max(epoch(m["received"]) for m in board["feeds"].values()) <= epoch(predictions["began"])
    assert epoch(predictions["began"]) <= epoch(predictions["finished"])
    runs = predictions["runs"]
    assert len({row["trace"] for row in runs}) == len(runs) == len(board["races"])
    for i, (k, rides) in enumerate(cases(board)):
        assert runs[i]["key"] == k
        check_run(runs[i], timetable(rides, epoch(board["start"])), i)


def receipt(proof, files, commits):
    assert proof["status"] == "completed" and proof["conclusion"] == "success"
    assert proof["url"] == REPO + f"/actions/runs/{proof['databaseId']}"
    sha = proof["headSha"]
    assert valid_hash(sha, 40)
    if commits:
        root = EVIDENCE.parent.parent
        for f in files:
            assert subprocess.check_output(["git", "show", sha + ":" + f], cwd=root) == (root / f).read_bytes()
    return epoch(proof["createdAt"])


def check_wave(w, commits=False, official=None):
    board, picks, outcome = [read(file_for(w, k)) for k in ("board", "picks", "results")]
    assert board["wave"] == outcome["wave"] == w and outcome["credit"] == CREDIT
    check_picks(board, picks)
    assert outcome["picks"] == digest(file_for(w, "picks"))
    plan, proof, source = (outcome[k] for k in ("plan", "seal", "source"))
    earlier = receipt(plan, FROZEN, commits)
    posted = receipt(proof, [*FROZEN, f"evidence/rail/{w}-board.json", f"evidence/rail/{w}-picks.json"], commits)
    assert earlier < min(epoch(m["received"]) for m in board["feeds"].values())
    assert epoch(picks["finished"]) <= posted < epoch(source["served"])
    assert source["url"] == API + "trains/2026-12-15" and valid_hash(source["sha256"], 64)
    if commits:
        subprocess.run(["git", "merge-base", "--is-ancestor", plan["headSha"], proof["headSha"]],
                       cwd=EVIDENCE.parent.parent, check=True)
    facts = outcome["facts"]
    if official is not None:
        assert facts == join(board, official)
    rows = []
    for (key, rides), row in zip(cases(board), picks["runs"]):
        result = settle(rides, facts, posted)
        assert result == outcome["scores"][key]
        rows.append((rides, row, result))
    return rows, dict(proof=proof, batch=picks["batch"], count=len(rows),
                      seconds_to_publish=posted-max(epoch(m["received"]) for m in board["feeds"].values()),
                      seconds_to_window=epoch(board["start"])-posted)


def reverse(loss):
    return None if loss is None else [max(loss)-d for d in loss]


def summary(rows):
    """One vote per pair. Missing, tied-token and late answers cannot earn wins."""
    totals, layers, wall, tokens = Counter(), defaultdict(Counter), [], Counter()
    seen, trains = set(), set()
    for rides, row, result in rows:
        assert row["trace"] not in seen
        seen.add(row["trace"])
        trains.update((r["date"], r["number"]) for r in rides)
        wall.append(row["ms"])
        for t in TASKS:
            tokens[t] += sum(sum(row["replies"][tag(t, v)]["usage"]) for v in range(4))
        totals[result["status"]] += 1
        a, b = [r["eta"] or r["arr"] for r in rides]
        loss, posted = result["loss"], [a-min(a, b), b-min(a, b)]
        totals["identical_posted_times"] += a == b
        totals["actual_tie"] += loss is not None and max(loss) == 0
        picks = row["picks"]
        swaps = responds(picks)
        totals["reversed_all_four"] += all(swaps)
        totals["reversed_calls"] += sum(swaps)
        totals["same_train_both_tasks_all_four"] += (None not in picks["earlier"] and
                                                     picks["earlier"] == picks["later"])
        results = {}
        for name, values in {**picks, "clock": [rules(rides)["clock"]] * 4}.items():
            costs = reverse(loss) if name == "later" else loss
            reference = reverse(posted) if name == "later" else posted
            h = results[name] = scores(values, costs)
            layers[name].update(h)
            layers[name]["posted_all_four"] += scores(values, reference)["all_four"]
            layers[name]["posted_normal"] += scores(values, reference)["normal"]
        totals["both_directions"] += results["earlier"]["all_four"] and results["later"]["all_four"]
        for name, baseline in (("earlier", "original"), ("contrast", "earlier")):
            x, y = results[baseline]["all_four"], results[name]["all_four"]
            totals[name + "_gained"] += y and not x
            totals[name + "_lost"] += x and not y
    return dict(pairs=len(rows), trains=len(trains), totals=dict(totals), strategies=dict(layers),
                tokens=dict(tokens), median_ms=round(median(wall), 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wave", action="append", choices=EVENING)
    parser.add_argument("--commits", action="store_true")
    parser.add_argument("--records", type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run without -O to enable all checks")
    everything, receipts = [], {}
    records = read(args.records) if args.records else None
    for w in args.wave or EVENING:
        items, receipts[w] = check_wave(w, args.commits, records)
        everything.extend(items)
    print(json.dumps(dict(seals=receipts, **summary(everything)), indent=2))
