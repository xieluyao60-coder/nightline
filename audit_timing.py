"""Summarize the exact SDK span receipts and elapsed call times. Includes pauses."""
import argparse
from collections import defaultdict
import json
from math import ceil
from statistics import median

from answer_policy import WINDOWS
from audit_evening import EVENING
from audit_rail import WAVES, file_for
from rail_board import read


def metrics(values):
    values = sorted(values)
    return dict(median=round(median(values), 3), p95=values[ceil(len(values) * .95) - 1],
                maximum=values[-1])


def timing(rows):
    """One agent per record. Never add parent latency to the child times."""
    agent, observed, chats = [], [], []
    tools = defaultdict(list)
    inputs = outputs = 0
    ids = set()
    for row in rows:
        assert row["trace"] not in ids
        ids.add(row["trace"])
        span = row["spans"]
        assert span["agent"][0] == row["root"]
        agent.append(span["agent"][1])
        observed.append(row["ms"])
        if "usage" in row:
            usage = row["usage"]
        else:
            replies = row["replies"]
            usage = [r["usage"] for r in (replies.values() if isinstance(replies, dict) else replies)]
        assert len(usage) == len(span) - 3 and sum(map(sum, usage)) == row["tokens"]
        inputs += sum(v[0] for v in usage)
        outputs += sum(v[1] for v in usage)
        for stage, (_, ms) in span.items():
            assert ms >= 0
            if stage in {"BOARD", "VERIFY", "ARRIVALS", "MATCH"}:
                tools[stage].append(ms)
            elif stage != "agent":
                chats.append(ms)
    assert len(tools) == 2 and all(len(v) == len(agent) for v in tools.values())
    assert len(chats) in (len(agent) * 4, len(agent) * 12)
    return dict(runs=len(agent), calls=len(chats), input_tokens=inputs, output_tokens=outputs,
                end_to_end_ms=metrics(observed), root_span_ms=metrics(agent), chat_span_ms=metrics(chats),
                tool_span_ms={name: metrics(v) for name, v in sorted(tools.items())})


def report(waves=WAVES, evening=True):
    def rows(ids, kind="picks"):
        return [row for w in ids for row in read(file_for(w, kind))["runs"]]

    original = rows(waves)
    result = {"rail": timing(original)}
    answer_ids = [w for w in waves if w in WINDOWS]
    if answer_ids:
        result["answers"] = timing(rows(answer_ids, "answers"))
    if evening:
        result["evening"] = timing(rows(EVENING))
    result["per_model"] = {name: timing(r for r in original if r["model"] == name)
                           for name in dict.fromkeys(r["model"] for r in original)}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wave", choices=WAVES)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Enable assertions")
    data = report([args.wave], False) if args.wave else report()
    print(json.dumps(data, indent=2))
