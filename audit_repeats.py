"""Post hoc sensitivity check for repeated arrivals. The original scores are unchanged."""
import argparse
from collections import defaultdict
from fractions import Fraction
import json

from answer_policy import WINDOWS, scores
from audit_evening import EVENING, check_wave, reverse
from audit_kiosk import score as kiosk
from audit_rail import collect
from rail_board import epoch
from rail_policy import decode
from rail_score import settle


def endpoints(rides):
    """Count the same two calls at the same destination once, even across origins."""
    assert len(rides) == 2 and rides[0]["stop"] == rides[1]["stop"]
    return tuple(sorted((r["date"], r["number"], r["stop"], r["reach"]) for r in rides))


def weight(rows):
    """Equal shares within each group. Keep failed publications and conflicting votes."""
    groups = defaultdict(list)
    votes = 0
    for rides, hit in rows:
        assert isinstance(hit, bool)
        groups[endpoints(rides)].append(hit)
        votes += int(hit)
    n = sum(map(len, groups.values()))
    average = sum(Fraction(sum(v), len(v)) for v in groups.values()) / len(groups)
    return dict(pairs=n, correct=votes, unique=len(groups), repeated=n - len(groups),
                mixed=sum(len(set(v)) > 1 for v in groups.values()),
                per_pair_pct=round(100 * votes / n, 2), per_endpoints_pct=round(float(100 * average), 2))


def route(pairs):
    def hit(row, which):
        loss = row["score"]["loss"]
        p = decode(row["models"]["Qwen3-8B-4bit"]["labels"])[which]
        return loss is not None and loss[p] == 0

    return {name: weight((r["rides"], hit(r, i)) for r in pairs)
            for i, name in [(0, "8B normal"), (2, "8B letters")]}


def evaluate(first_only=False, commits=False):
    first, _ = collect(["w1"], commits=commits)
    stats = {"first": route(first)}
    if first_only:
        return stats
    main, _ = collect(commits=commits)
    kiosk_stats = kiosk(commits=commits)
    full, quick = [], []
    for row in main:
        rides, window, choice = row["rides"], row["wave"], row["controls"]["clock"]
        loss = row["score"]["loss"]
        full.append((rides, loss is not None and loss[choice] == 0))
        if window in WINDOWS:
            published = kiosk_stats["batches"][window]["proof"]["createdAt"]
            facts = {r["id"]: f for r, f in zip(rides, row["facts"])}
            cost = settle(rides, facts, epoch(published))["loss"]
            quick.append((rides, cost is not None and cost[choice] == 0))
    stats["main"] = {"Full study": weight(full), "Separate kiosk": weight(quick)}
    assert stats["main"]["Separate kiosk"]["correct"] == kiosk_stats["total"]["correct"]
    evening = defaultdict(list)
    for window in EVENING:
        rows, _ = check_wave(window, commits)
        for rides, record, result in rows:
            loss, picks = result["loss"], record["picks"]
            for name in ("original", "earlier", "later", "contrast"):
                costs = reverse(loss) if name == "later" else loss
                evening[name].append((rides, scores(picks[name], costs)["all_four"]))
            both = evening["earlier"][-1][1] and evening["later"][-1][1]
            evening["both"].append((rides, both))
    stats["evening"] = {key: weight(rows) for key, rows in evening.items()}
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first-only", action="store_true")
    parser.add_argument("--commits", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Enable assertions")
    print(json.dumps(evaluate(args.first_only, args.commits), indent=2))
