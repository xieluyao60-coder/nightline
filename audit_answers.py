"""Check the new answer formats on the same held-out boards, without running a model."""
import argparse
from collections import Counter, defaultdict
import json
import math
from statistics import median
import subprocess

from answer_policy import ARMS, LIMIT, MODEL, WINDOWS, prompt, resolve, scores
from audit_rail import collect, digest, file_for, valid_hash
from rail_board import EVIDENCE, cases, epoch, read
from rail_policy import VIEWS, decode, timetable


def check_record(row, table):
    arm = row["arm"]
    assert arm in ARMS and len(row["replies"]) == len(row["picks"]) == 4
    assert valid_hash(row["trace"], 32) and valid_hash(row["root"], 16)
    assert row["ms"] > 0 and set(row["spans"]) == {"agent", "ARRIVALS", *VIEWS, "MATCH"}
    assert row["root"] == row["spans"]["agent"][0]
    assert all(valid_hash(sid, 16) and ms >= 0 for sid, ms in row["spans"].values())
    assert len({s[0] for s in row["spans"].values()}) == 7
    tokens = 0
    for v, r in enumerate(row["replies"]):
        _, _, offered = prompt(arm, table, v)
        text, margin, finish = r["text"], r["margin"], r["finish"]
        assert isinstance(text, str) and finish in ("stop", "length")
        incoming, outgoing = r["usage"]
        assert incoming > 0 and 0 < outgoing <= LIMIT[arm]
        tokens += incoming + outgoing
        if arm == "free":
            assert margin is None
        else:
            assert text in offered
            assert (margin is None) == (offered[0] == offered[1])
            if margin is not None:
                assert math.isfinite(margin)
            if margin:
                assert text == offered[int(margin < 0)]
        assert row["picks"][v] == resolve(arm, table, v, text, finish, margin)
    assert tokens == row["tokens"]


def check_answers(board, answers):
    assert board["wave"] == answers["wave"] and answers["model"] == MODEL
    assert valid_hash(answers["batch"], 10)
    pairs = list(cases(board))
    assert len(answers["runs"]) == len(pairs) * len(ARMS)
    groups = defaultdict(dict)
    traces = set()
    for k, row in enumerate(answers["runs"]):
        i, j = divmod(k, len(ARMS))
        key, rides = pairs[i]
        a = (i + j) % len(ARMS)
        assert row["key"] == key and row["arm"] == ARMS[a] and row["rotation"] == (i + a) % 4
        check_record(row, timetable(rides, epoch(board["start"])))
        assert row["trace"] not in traces
        traces.add(row["trace"])
        groups[key][row["arm"]] = row
    assert all(set(group) == set(ARMS) for group in groups.values())
    return groups


def join_answers(wave, proof, commits):
    assert wave in WINDOWS
    path = file_for(wave, "answers")
    answers = read(path)
    board = read(file_for(wave, "board"))
    assert answers["source"] == digest(file_for(wave, "board"))
    assert max(epoch(f["received"]) for f in board["feeds"].values()) <= epoch(answers["began"])
    assert epoch(answers["began"]) <= epoch(answers["finished"]) <= epoch(proof["createdAt"])
    if commits:
        root = EVIDENCE.parent.parent
        published = subprocess.check_output(
            ["git", "show", proof["headSha"] + ":" + path.relative_to(root).as_posix()], cwd=root)
        assert published == path.read_bytes(), "Answer changed after publication"
    return check_answers(board, answers), dict(batch=answers["batch"], sha256=digest(path),
                                               began=answers["began"], finished=answers["finished"])


def evaluate(pairs, waves, commits=False):
    """Every repeated inference is scored against the very same arrival records."""
    choices, seals = {}, {}
    rows = {arm: Counter() for arm in ("original", *ARMS)}
    timings = defaultdict(list)
    ids = set()
    for wave, receipt in waves.items():
        group, seals[wave] = join_answers(wave, receipt["proof"], commits)
        choices.update(group)
    assert set(choices) == {r["key"] for r in pairs}
    changes = Counter()
    for pair in pairs:
        key, loss = pair["key"], pair["score"]["loss"]
        a, b = [r["eta"] or r["arr"] for r in pair["rides"]]
        posted = [a - min(a, b), b - min(a, b)]
        base = pair["models"][MODEL]
        runs = {"original": {**base, "picks": list(decode(base["labels"]))}, **choices[key]}
        row_hits = {}
        for arm, run in runs.items():
            assert run["trace"] not in ids
            ids.add(run["trace"])
            values = rows[arm]
            values["pairs"] += 1
            values["tokens"] += run["tokens"]
            timings[arm].append(run["ms"])
            if arm != "original":
                values["zero_margin"] += sum(r["margin"] == 0 for r in run["replies"])
                values["capped"] += sum(r["finish"] == "length" for r in run["replies"])
            values["tied_board"] += a == b
            actual = scores(run["picks"], loss)
            forecast = scores(run["picks"], posted)
            row_hits[arm] = actual
            values.update(actual)
            for metric in ("all_four", "normal", "correct"):
                values["posted_" + metric] += forecast[metric]
        for metric in ("normal", "all_four"):
            x, y = row_hits["original"][metric], row_hits["time"][metric]
            changes[metric + "_gained"] += y and not x
            changes[metric + "_lost"] += x and not y
    stats = {key: dict(value, median_ms=round(median(timings[key]), 3)) for key, value in rows.items()}
    return dict(seals=seals, arms=stats, changes=dict(changes)), choices


def development():
    """Recompute the exploratory numbers using posted times only."""
    raw = read(EVIDENCE / "answer-development.json")
    path = file_for("w1", "board")
    assert raw["source"] == digest(path) and raw["model"] == MODEL and raw["wave"] == "w1"
    board = read(path)
    result = {arm: Counter() for arm in ARMS}
    assert set(raw["boards"]) == set(dict(cases(board)))
    for key, rides in cases(board):
        table = timetable(rides, epoch(board["start"]))
        arrivals = [r["arrive"] for r in table]
        loss = [int(t != min(arrivals)) for t in arrivals]
        for arm in ARMS:
            replies = raw["boards"][key][arm]
            choices = [resolve(arm, table, v, r["text"], r["finish"], r["margin"])
                       for v, r in enumerate(replies)]
            result[arm].update(scores(choices, loss))
            result[arm]["ties"] += sum(r["margin"] == 0 for r in replies)
            if arm == "time":
                unaudited = [arrivals.index(r["text"]) for r in replies]
                result[arm]["before_tie_check"] += scores(unaudited, loss)["all_four"]
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--commits", action="store_true")
    p.add_argument("--wave", action="append", choices=WINDOWS)
    p.add_argument("--development", action="store_true")
    p.add_argument("--json", action="store_true")
    args = p.parse_args()
    if not __debug__:
        p.error("Run without -O to enable the checks")
    if args.development:
        print(json.dumps(development(), indent=2))
        raise SystemExit(0)
    items, batches = collect(args.wave or WINDOWS, commits=args.commits)
    report, _ = evaluate(items, batches, args.commits)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(MODEL, len(items), "shared boards")
        for name, r in report["arms"].items():
            print(f"{name:9} normal {r['normal']:3}  all four {r['all_four']:3}  "
                  f"on posted clocks {r['posted_all_four']:3}  unmatched replies {r['invalid']:3}")
        print(report["changes"])
