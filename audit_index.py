"""Compare transcribed Sentry aggregates to the published receipts. No Sentry access needed.

These are observations from Explore on 15 December 2026. A local match checks
the transcription against the SDK records. It cannot authenticate ingestion.
"""
from collections import Counter
import json

from signal_bank import ROOT
from verify import check

# Agent runs, NEXT calls, FARE calls, chat spans per checkpoint, root outcome table.
# Each row in the table uses the column order in OUTCOMES.
OUTCOMES = ("correct", "wrong", "unanswered", "withheld", "false_call")
OBSERVED = {
    "signal": ("29b7cade0d", 2592, 763, 704, 163, {
        "scope": (451, 125, 72, 333, 315),
        "signal": (567, 0, 81, 639, 9),
    }),
    "retest": ("d5100e4594", 3888, 1026, 1035, 229, {
        "scope": (480, 114, 54, 378, 270),
        "signal": (558, 0, 90, 630, 18),
        "signal_v2": (603, 0, 45, 630, 18),
    }),
}
# Boolean group nightline.revised, filtered to the retest signal_v2 arm.
RETEST_REVISIONS = {
    False: (488, 0, 45, 630, 17),
    True: (115, 0, 0, 0, 1),
}


def table(counts, expected):
    rows = {key: tuple(values[x] for x in OUTCOMES) for key, values in counts.items()}
    check(rows == expected, f"Aggregate mismatch {rows}")


def verify(environment, data):
    batch, roots, departures, fares, per_model, observed = OBSERVED[environment]
    check(data["batch"] == batch and len(set(data["models"])) == 9, "Batch or model list")
    ids, chats, tools = set(), Counter(), Counter()
    totals = {variant: Counter() for variant in observed}
    revisions = {flag: Counter() for flag in RETEST_REVISIONS}
    for row in data["records"]:
        for model, arms in row["runs"].items():
            check(set(arms) == set(observed), "Unexpected arms")
            for arm, run in arms.items():
                ids.add(run["trace"])
                check(run["outcome"] in OUTCOMES, "Unknown outcome")
                totals[arm][run["outcome"]] += 1
                if arm == "signal_v2":
                    revisions[run["reply"] != run["action"]][run["outcome"]] += 1
                if "chat" in run["spans"]:
                    chats[model] += 1
                if "execute_tool" in run["spans"]:
                    tools[run["action"].split()[0]] += 1
    check(len(ids) == roots, "Root count")
    check(chats == {m: per_model for m in data["models"]}, "Chats by model")
    check(tools == {"NEXT": departures, "FARE": fares}, "Tool counts")
    table(totals, observed)
    if environment == "retest":
        table(revisions, RETEST_REVISIONS)
    return ids, roots + sum(chats.values()) + sum(tools.values())


def main():
    traces, spans = set(), 0
    for env in OBSERVED:
        data = json.loads((ROOT / "docs" / (env + ".json")).read_text())
        ids, count = verify(env, data)
        check(traces.isdisjoint(ids), "Reused trace between batches")
        traces.update(ids)
        spans += count
        print(env, data["batch"], len(ids), "roots,", count, "spans")
    print("Sentry count transcription matches the SDK records for", len(traces), "traces and", spans, "spans.")


if __name__ == "__main__":
    main()
