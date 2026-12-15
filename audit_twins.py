"""Post hoc check for identical inputs with opposite real winners. No model or network."""
import argparse
from collections import defaultdict
import json

from audit_evening import check_wave
from audit_rail import PRIMARY, WAVES, collect, file_for
from evening_policy import EVENING, MODEL, offer, tag
from rail_board import EVIDENCE, epoch, read
from rail_policy import VIEWS, instruction, prompt_digest, timetable

EXAMPLE = ("w1-040", "e1-040")


def bounds(samples, include_route):
    """Best hindsight choices with one fixed answer per key. Ties allow both answers."""
    groups = defaultdict(list)
    for item in samples:
        key = item["prompts"]
        if include_route:
            key = (key, item["service"])
        groups[key].append(item)
    conflicts = []
    minimum_misses = minimum_seconds = 0
    for records in groups.values():
        losses = [item["loss"] for item in records]
        assert all(len(p) == 2 and min(p) == 0 for p in losses)
        errors = [sum(p[choice] > 0 for p in losses) for choice in (0, 1)]
        minimum_misses += min(errors)
        minimum_seconds += min(sum(p[choice] for p in losses) for choice in (0, 1))
        if min(errors):
            conflicts.append([item["key"] for item in records])
    return dict(distinct=len(groups), repeated=sum(len(v) > 1 for v in groups.values()),
                conflicts=len(conflicts), minimum_misses=minimum_misses,
                minimum_excess_seconds=minimum_seconds, examples=conflicts)


def observation(rides, start, row, score, facts, evening):
    if score["status"] != "observed":
        return None
    table = timetable(rides, epoch(start))
    prompts, replies, usage = [], [], []
    for v in range(4):
        system, dialog = instruction(False, table, v)
        assert offer("original", table, v) == (system, dialog[0], ("A", "B"))
        prompts.append((system, dialog[0]))
        if evening:
            call = row["replies"][tag("original", v)]
            replies.append(call["text"])
            usage.append(call["usage"])
        else:
            replies.append(row["labels"][v])
            usage.append(row["usage"][v])
    service = (rides[0]["origin"], rides[0]["stop"], rides[0]["line"], rides[1]["line"])
    return dict(key=row["key"], trace=row["trace"], service=service, table=table,
                prompts=tuple(prompts), digest=prompt_digest(table), labels="".join(replies), usage=usage,
                lines=[r["line"] + " " + str(r["number"]) for r in rides],
                scheduled=[r["dep"] for r in rides], left=[f["left"] for f in facts],
                due=[r["eta"] or r["arr"] for r in rides], reached=[f["reached"] for f in facts],
                loss=score["loss"])


def compare(commits=False, waves=WAVES, evening=EVENING):
    assert PRIMARY == MODEL and not read(EVIDENCE.parent / "checkpoints.json")[MODEL]["fold"]
    main, proof = collect(waves, commits=commits)
    cases = [observation(item["rides"], proof[item["wave"]]["start"], item["models"][MODEL],
                         item["score"], item["facts"], False) for item in main]
    for wave in evening:
        samples, _ = check_wave(wave, commits=commits)
        facts = read(file_for(wave, "results"))["facts"]
        for rides, row, result in samples:
            cases.append(observation(rides, EVENING[wave], row, result,
                                     [facts[r["id"]] for r in rides], True))
    eligible = [case for case in cases if case is not None]
    selected = {r["key"]: r for r in eligible if r["key"] in EXAMPLE}
    a, b = (selected[key] for key in EXAMPLE)
    for key in ("prompts", "service", "table", "digest", "labels", "usage"):
        assert a[key] == b[key], key
    assert len(a["prompts"]) == len(VIEWS) == 4
    assert a["trace"] != b["trace"] and a["loss"][0] > 0 and b["loss"][1] > 0
    summary = dict(total=len(cases), eligible=len(eligible), excluded=len(cases)-len(eligible),
                   prompt_only=bounds(eligible, False), same_route=bounds(eligible, True))
    assert summary["same_route"]["minimum_misses"] <= summary["prompt_only"]["minimum_misses"]
    summary["example"] = [{k: v for k, v in item.items() if k != "prompts"} for item in (a, b)]
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commits", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run without -O to enable checks")
    print(json.dumps(compare(args.commits), indent=2))
