"""Offline audit of a prospective two-train study, using Python 3.10+ only."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median
import subprocess

from rail_board import API, CREDIT, EVIDENCE, NAMES, ROUTES, board_url, cases, epoch, pair, read
from rail_policy import VIEWS, decide, decode, prompt_digest, request, rules, timetable
from rail_score import grade, join, summarize_run

WAVES = tuple(f"w{i}" for i in range(1, 7))
BASE = epoch("2026-12-15T12:00:00Z")
MORNING = tuple(f"m{i}" for i in range(1, 7))
MORNING_BASE = epoch("2026-12-16T03:30:00Z")
MORNING_PLAN = "3677411d0470336af700d4f5ade790639f4a10a4"
REPO = "https://github.com/xieluyao60-coder/nightline"
PLAN = "defa2129df79e5827eb3950d48c7289a75453e39"
MODELS = list(read(EVIDENCE.parent / "checkpoints.json")) + list(read(EVIDENCE / "extra.json"))
PRIMARY = MODELS[0]
TAGS = ["agent", "BOARD", *VIEWS, "VERIFY"]
SUFFIXES = ["board", "picks", "results", "links"]


def file_for(w, key):
    return EVIDENCE / f"{w}-{key}.json"


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def load_wave(w):
    return [read(file_for(w, suffix)) for suffix in SUFFIXES]


def valid_hash(s, length):
    return isinstance(s, str) and len(s) == length and re.fullmatch("[a-f0-9]+", s) is not None


def check_board(board):
    start = epoch(board["start"])
    base, sequence = (MORNING_BASE, MORNING) if board["wave"] in MORNING else (BASE, WAVES)
    assert start == base + 1800 * sequence.index(board["wave"])
    assert board["credit"] == CREDIT and set(board["feeds"]) == set(NAMES)
    for station, feed in board["feeds"].items():
        assert feed["url"] == board_url(station, 80, 4)
        assert valid_hash(feed["sha256"], 64) and feed["records"] > 0
        assert -2 <= epoch(feed["received"]) - epoch(feed["served"]) <= 100
        assert epoch(feed["received"]) < start - 60
    ids = set()
    for ride in board["offers"]:
        a, b = ride["origin"], ride["stop"]
        assert (a, b) in ROUTES and ride["id"] not in ids
        assert set(ride) == set("id origin stop date number line version leave reach dep arr etd eta".split())
        assert ride["id"] == "-".join(str(ride[k]) for k in "origin stop date number leave reach".split())
        assert 0 <= ride["leave"] < ride["reach"]
        assert start <= ride["dep"] < start + 2700 and ride["dep"] < ride["arr"]
        assert (ride["etd"] or ride["dep"]) < (ride["eta"] or ride["arr"])
        ids.add(ride["id"])
    assert board["races"] == pair(board["offers"], start, board["wave"])
    assert len(board["races"]) == len(dict(cases(board))) > 0


def check_predictions(board, picks):
    pairs, start = dict(cases(board)), epoch(board["start"])
    assert valid_hash(picks["batch"], 10)
    assert max(epoch(m["received"]) for m in board["feeds"].values()) <= epoch(picks["began"])
    assert epoch(picks["began"]) <= epoch(picks["finished"])
    assert len(picks["runs"]) == len(pairs) * len(MODELS)
    assert set(picks["controls"]) == set(pairs)
    for key, rides in pairs.items():
        expected = dict(**rules(rides), prompt=prompt_digest(timetable(rides, start)))
        assert picks["controls"][key] == expected
    groups = defaultdict(dict)
    for i, row in enumerate(picks["runs"]):
        key, name, labels = row["key"], row["model"], row["labels"]
        assert name == MODELS[i // len(pairs)] and name not in groups[key]
        assert row["rotation"] == (i // len(pairs) + i % len(pairs)) % 4
        assert valid_hash(row["trace"], 32) and valid_hash(row["root"], 16)
        assert row["ms"] >= 0 and row["spans"]["agent"][0] == row["root"]
        assert set(row["spans"]) == set(TAGS)
        assert all(valid_hash(sid, 16) and ms >= 0 for sid, ms in row["spans"].values())
        assert len({entry[0] for entry in row["spans"].values()}) == 7
        assert len(row["usage"]) == 4 and sum(map(sum, row["usage"])) == row["tokens"]
        assert all(x > 0 and 0 < y <= 10 for x, y in row["usage"])
        expected = decide(timetable(pairs[key], start), labels)
        assert all(row[k] == value for k, value in expected.items())
        assert row["choice"] == picks["controls"][key]["clock"]
        groups[key][name] = row
    assert all(list(groups[k]) == MODELS for k in pairs)
    return groups


def check_wave(w, *, commits=False, official=None):
    board, picks, observed, links = load_wave(w)
    assert all(obj["wave"] == w for obj in [board, picks, observed, links])
    check_board(board)
    groups = check_predictions(board, picks)
    proof, source = observed["seal"], observed["source"]
    assert observed["credit"] == CREDIT
    assert proof["wave"] == w and proof["status"] == "completed" and proof["conclusion"] == "success"
    assert proof["url"] == REPO + f"/actions/runs/{proof['databaseId']}"
    assert valid_hash(proof["headSha"], 40) and proof["jobs"]["deploy"] == "success"
    assert picks["source"] == digest(file_for(w, "board"))
    assert observed["picks"] == digest(file_for(w, "picks"))
    assert epoch(picks["finished"]) <= epoch(proof["createdAt"]) < epoch(source["served"])
    assert epoch(source["received"]) <= epoch(links["began"]) <= epoch(links["finished"])
    assert source["url"] == API + "trains/" + board["start"][:10] and valid_hash(source["sha256"], 64)
    if commits:
        root = EVIDENCE.parent.parent
        for suffix in ("board", "picks"):
            path = file_for(w, suffix)
            contents = subprocess.check_output(["git", "show", proof["headSha"] + ":" +
                                                path.relative_to(root).as_posix()], cwd=root)
            assert contents == path.read_bytes(), "Published data changed after departure"
        plan = MORNING_PLAN if w in MORNING else PLAN
        subprocess.run(["git", "merge-base", "--is-ancestor", plan, proof["headSha"]], cwd=root, check=True)
    facts = observed["facts"]
    assert set(facts) == {r["id"] for _, rides in cases(board) for r in rides}
    for record in facts.values():
        if record["status"] == "observed":
            assert record["left"] < record["reached"] <= epoch(source["received"]) + 1
    assert observed["scores"] == grade(board, picks, facts, proof["createdAt"])
    if official is not None:
        # Later records can have a higher version. Match the outcomes, not their version counters.
        for ride, sample in join(board, official).items():
            assert all(sample[k] == facts[ride][k] for k in ("left", "reached", "status")), ride
    assert links["batch"] == picks["batch"] and len(links["links"]) == len(picks["runs"])
    ids, effects = set(), Counter()
    for row in picks["runs"]:
        trace, span, parent = links["links"][row["trace"]]
        assert valid_hash(trace, 32) and valid_hash(span, 16) and parent == row["root"]
        assert trace != row["trace"] and trace not in ids and row["trace"] not in ids
        ids.update((trace, row["trace"]))
        effects[summarize_run(row, observed["scores"][row["key"]])["effect"]] += 1
    assert dict(effects) == links["effects"]
    return board, picks, observed, links, groups, ids


def metrics(losses):
    known = [s for s in losses if s is not None]
    return dict(all=len(losses), observed=len(known), correct=known.count(0),
                within60=sum(s <= 60 for s in known), seconds=sum(known),
                worst=max(known, default=0))


def model_summary(samples):
    counts, effects, timed, ordinary, balanced, stable, unanimous = Counter(), Counter(), [], [], [], [], []
    tokens = switches = 0
    by_view = [[] for _ in VIEWS]
    for row, score in samples:
        loss = score["loss"]
        picks = decode(row["labels"])
        counts[row["pattern"]] += 1
        evaluation = summarize_run(row, score)
        effects[evaluation["effect"]] += 1
        switches += row["revised"]
        tokens += row["tokens"]
        timed.append(row["ms"])
        ordinary.append(None if loss is None else loss[row["proposed"]])
        stable.append(None if loss is None else loss[row["stable_only"]])
        unanimous.append(evaluation["all_four"])
        for v, idx in enumerate(picks):
            value = None if loss is None else loss[idx]
            balanced.append(value)
            by_view[v].append(value)
    return dict(normal=metrics(ordinary), four=len(unanimous), robust=sum(unanimous),
                pooled=metrics(balanced), consistent_policy=metrics(stable), switches=switches,
                views=[metrics(values)["correct"] for values in by_view],
                pattern=dict(counts), effects=dict(effects), tokens=tokens, median_ms=round(median(timed), 3))


def rollup(pairs):
    controls = {key: [] for key in ("first", "departure", "schedule", "clock")}
    crosses = Counter()
    close, far, physical, unique, from_stop = [], [], set(), set(), set()
    records = defaultdict(list)
    for item in pairs:
        x, y = rides = item["rides"]
        score = item["score"]
        loss, ctrl = score["loss"], item["controls"]
        crosses[score["status"]] += 1
        for key in controls:
            controls[key].append(None if loss is None else loss[ctrl[key]])
        for name, row in item["models"].items():
            records[name].append((row, score))
        for r in rides:
            unique.add((r["date"], r["number"]))
            from_stop.add((r["date"], r["number"], r["leave"]))
        physical.add(tuple(sorted((r["date"], r["number"]) for r in rides)))
        gap = abs((x["eta"] or x["arr"]) - (y["eta"] or y["arr"]))
        (close if gap <= 120 else far).append(controls["clock"][-1])
        crosses["estimate_available"] += any(r["eta"] is not None for r in rides)
        crosses["forecast_tie"] += gap == 0
        crosses["depart_tie"] += x["dep"] == y["dep"]
        crosses["schedule_changed"] += ctrl["schedule"] != ctrl["clock"]
        crosses["first_changed"] += ctrl["first"] != ctrl["clock"]
        if loss is not None:
            crosses["actual_tie"] += max(loss) == 0
            for baseline in ("schedule", "first", "departure"):
                before, after = loss[ctrl[baseline]], loss[ctrl["clock"]]
                crosses[baseline + "_helped"] += before > after
                crosses[baseline + "_hurt"] += before < after
                crosses[baseline + "_saved"] += max(0, before - after)
                crosses[baseline + "_added"] += max(0, after - before)
    return dict(n=len(pairs), trains=len(unique), departures=len(from_stop), physical_pairs=len(physical),
                totals=dict(crosses), policies={k: metrics(v) for k, v in controls.items()},
                close=metrics(close), far=metrics(far), models={n: model_summary(v) for n, v in records.items()})


def collect(waves=WAVES, **options):
    all_pairs, batches, ids = [], {}, set()
    for w in waves:
        board, picks, observed, links, groups, here = check_wave(w, **options)
        assert not ids & here
        ids.update(here)
        batches[w] = dict(batch=picks["batch"], proof=observed["seal"], feeds=board["feeds"],
                          began=picks["began"], finished=picks["finished"], observed=observed["source"],
                          hashes={suffix: digest(file_for(w, suffix)) for suffix in SUFFIXES},
                          start=board["start"], count=len(board["races"]))
        for key, rides in cases(board):
            all_pairs.append(dict(key=key, rides=rides, models=groups[key], wave=w,
                                  controls=picks["controls"][key], score=observed["scores"][key],
                                  facts=[observed["facts"][r["id"]] for r in rides]))
    assert len({row["key"] for row in all_pairs}) == len(all_pairs)
    assert len(ids) == 2 * len(MODELS) * len(all_pairs)
    return all_pairs, batches


def explain(prefix, pairs, waves):
    if not prefix or len(prefix) < 6:
        raise ValueError("Pass at least six characters of a forecast or settlement trace")
    hits = []
    for w in waves:
        links = read(file_for(w, "links"))["links"]
        for item in pairs:
            if item["wave"] != w:
                continue
            for name, row in item["models"].items():
                settled = links[row["trace"]]
                if not any(s.startswith(prefix.lower()) for s in (row["trace"], settled[0])):
                    continue
                table = timetable(item["rides"], epoch(waves[w]["start"]))
                receipts = [dict(view=VIEWS[v], prompt=request(table, v), answer=row["labels"][v],
                                 train=item["rides"][idx]["number"]) for v, idx in enumerate(decode(row["labels"]))]
                hits.append(dict(pair=item["key"], checkpoint=name, proof=waves[w]["proof"],
                                 forecast=row, prompts=receipts, rides=item["rides"], actuals=item["facts"],
                                 loss=item["score"]["loss"], linked=settled,
                                 result=summarize_run(row, item["score"])))
    if len(hits) != 1:
        raise ValueError(f"{len(hits)} matches. Check the trace prefix.")
    return hits[0]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--commits", action="store_true", help="Check sealed files using a full Git checkout")
    p.add_argument("--records", type=Path, help="Also compare to Fintraffic's dated JSON response")
    p.add_argument("--wave", action="append", choices=WAVES + MORNING, help="Limit to the named windows")
    p.add_argument("--trace", help="Print one recorded SDK trace and its result")
    p.add_argument("--json", action="store_true")
    args = p.parse_args()
    if not __debug__:
        p.error("Run without -O to enable all checks")
    official = read(args.records) if args.records else None
    if args.wave and {w in MORNING for w in args.wave} == {True, False}:
        p.error("Report each date separately")
    pairs, waves = collect(args.wave or WAVES, commits=args.commits, official=official)
    report = rollup(pairs)
    if args.trace or args.json:
        result = explain(args.trace, pairs, waves) if args.trace else report
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return
    print(CREDIT)
    print(len(pairs), "pairs,", report["trains"], "trains,", len(MODELS) * len(pairs), "agent traces")
    for w, data in waves.items():
        print(w, data["proof"]["createdAt"], data["count"], data["proof"]["url"])
    for key, data in report["policies"].items():
        print(f"{key:10} {data['correct']}/{data['all']}  excess {data['seconds']}s")
    for name, m in report["models"].items():
        print(f"{name:32} normal {m['normal']['correct']:4}  all four {m['robust']:4}  {m['pattern']}")


if __name__ == "__main__":
    main()
