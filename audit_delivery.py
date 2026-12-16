"""Check the Sentry Explore readings against the offline run records.

HTTP receipts, service counts and local span records are separate evidence.
This can detect a mismatch. It cannot authenticate a screenshot or an HTTP response.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from answer_policy import WINDOWS
from audit_evening import EVENING, check_wave as evening_check
from audit_rail import MORNING, WAVES, collect, file_for
from rail_board import EVIDENCE, epoch, read
from rail_score import summarize_run


def local(waves, evening=False):
    morning = bool(waves) and all(w in MORNING for w in waves)
    assert (morning and not evening) or all(w in WAVES for w in waves)
    pairs, _ = collect(waves)
    units, patterns, effects, arms, ids = {}, Counter(), Counter(), Counter(), set()
    groups = {"rail": Counter(), "answers": Counter()}
    changes = {"helped": Counter(), "hurt": Counter()}
    forecasts = {}
    for item in pairs:
        for row in item["models"].values():
            patterns[row["pattern"]] += 1
            result = summarize_run(row, item["score"])
            effects[result["effect"]] += 1
            if result["effect"] in changes:
                changes[result["effect"]][row["pattern"]] += 1
            forecasts[row["trace"]] = (item["key"], result["effect"])
    for w in waves:
        for kind in (["forecast", "settle", "answers"] if w in WINDOWS else ["forecast", "settle"]):
            a = kind == "answers"
            env = groups["answers" if a else "rail"]
            data = read(file_for(w, "answers" if a else "picks"))
            key = w + "-" + kind
            if kind == "settle":
                labels = read(file_for(w, "links"))
                assert labels["batch"] == data["batch"]
                rows = labels["links"]
                traces = {values[0] for values in rows.values()}
                n = len(rows)
                env["rail.settle"] += n
                count = n
            else:
                rows = data["runs"]
                n = len(rows)
                traces = {row["trace"] for row in rows}
                env["gen_ai.invoke_agent"] += n
                count = 0
                for row in rows:
                    tags = set(row["spans"])
                    expected = {"ARRIVALS", "MATCH"} if a else {"BOARD", "VERIFY"}
                    assert len(tags) == 7 and {"agent", *expected} <= tags
                    env["gen_ai.execute_tool"] += len(expected)
                    env["gen_ai.chat"] += len(tags) - 1 - len(expected)
                    count += len(tags)
                    if a:
                        arms[row["arm"]] += 1
            assert len(traces) == n and not ids.intersection(traces)
            ids.update(traces)
            units[key] = dict(batch=data["batch"], traces=n, spans=count)
    result = dict(rail=dict(groups["rail"]), patterns=dict(patterns), effects=dict(effects))
    if morning:
        result["morning"] = result.pop("rail")
    if groups["answers"]:
        result.update(answers=dict(groups["answers"]), arms=dict(arms))
    if evening:
        from_evening = Counter()
        normal = Counter()
        for w in EVENING:
            samples, receipt = evening_check(w)
            count = 0
            for _, row, _ in samples:
                assert row["trace"] not in ids
                ids.add(row["trace"])
                assert len(row["spans"]) == 15
                from_evening["gen_ai.invoke_agent"] += 1
                from_evening["gen_ai.execute_tool"] += 2
                from_evening["gen_ai.chat"] += len(row["replies"])
                original = row["replies"]["original.board"]["text"]
                earlier = row["picks"]["earlier"][0]
                chosen = "NO_MATCH" if earlier is None else "AB"[earlier]
                normal[original + " to " + chosen] += 1
                count += len(row["spans"])
            units[w + "-evening"] = dict(batch=receipt["batch"], traces=len(samples), spans=count)
        result.update(evening=dict(from_evening), choices=dict(normal))
    if list(waves) == list(WAVES):
        result["byEffect"] = {key: dict(counts) for key, counts in changes.items()}
    return units, result, forecasts


def compare_inputs(lookup):
    """Reproduce the short checksums of visible Explore cells, separately from the SHA-256 archive."""
    from audit_twins import compare as compare_twins
    from rail_policy import request, VIEWS

    def checksum(table, i):
        body = json.dumps([{"role": "user", "content": request(table, i)}], separators=(",", ":"))
        value = 2166136261
        for byte in body.encode("ascii"):
            value = ((value ^ byte) * 16777619) & 0xffffffff
        return f"{value:08x}"

    assert lookup["order"] == list(VIEWS) and lookup["field"] == "gen_ai.input.messages"
    assert lookup["checksum"] == "FNV-1a-32" and len(lookup["traces"]) == 2
    examples = compare_twins(False, ["w1"], ["e1"])["example"]
    for item in examples:
        w = item["key"].split("-")[0]
        obs = lookup["traces"][item["trace"]]
        assert obs["env"] == ("rail" if w == "w1" else "evening")
        assert obs["inputs"] == [checksum(item["table"], i) for i in range(4)]
        assert obs["outputs"] == list(item["labels"])
        row, = [r for r in read(file_for(w, "picks"))["runs"] if r["trace"] == item["trace"]]
        prefix = "" if w == "w1" else "original."
        assert obs["chat"] == [row["spans"][prefix + v][0][:8] for v in VIEWS]
        if w == "e1":
            for arm in ("earlier", "later"):
                stages = [arm + "." + v for v in VIEWS]
                assert obs[arm] == [row["spans"][key][0][:8] for key in stages]
                assert obs[arm + "Outputs"] == [row["replies"][key]["text"] for key in stages]


def compare_morning_roots(observation, receipts, waves):
    """Recreate both Explore tables using only the decisions published before departure."""
    assert list(waves) == list(MORNING)
    when = epoch(observation["asOf"])
    assert all(epoch(receipts[w + "-forecast"]["last"]) <= when for w in waves)
    model = observation["checkpoint"]
    assert model == "Qwen3-8B-4bit"
    names, replies = Counter(), Counter()
    for wave in waves:
        for run in read(file_for(wave, "picks"))["runs"]:
            names[run["model"]] += 1
            if run["model"] == model:
                replies[run["labels"]] += 1
    assert dict(names) == observation["models"]
    assert dict(replies) == observation["replies"]
    assert sum(n for letters, n in replies.items() if letters[0] == letters[2]) == observation["sameLetter"]


def compare(path):
    evidence = read(path)
    waves = evidence["windows"]
    sequence = MORNING if waves and waves[0] in MORNING else WAVES
    assert waves == [w for w in sequence if w in waves]
    assert len(waves) == len(set(waves)) and waves
    summary, expected, forecasts = local(waves, evening=evidence.get("evening", False))
    receipts = evidence["http"]
    assert set(summary) == set(receipts)
    for name, values in summary.items():
        receipt = receipts[name]
        w, kind = name.split("-")
        assert (receipt["phase"], receipt["wave"]) == (kind, w)
        assert receipt["status"] == 200 and receipt["limited"] == 0
        assert all(receipt[k] == v for k, v in values.items())
        assert values["traces"] <= receipt["accepted"] <= values["spans"]
        assert epoch(receipt["first"]) <= epoch(receipt["last"]) <= epoch(evidence["asOf"])
    if waves == list(MORNING):
        assert "hurtLookup" in evidence
        assert epoch(evidence["forecastRead"]["asOf"]) <= epoch(evidence["asOf"])
        compare_morning_roots(evidence["forecastRead"], receipts, waves)
    actual = evidence["explore"]
    assert actual == expected, (actual, expected)
    example = evidence["lookup"]
    key, effect = forecasts[example["forecast"]]
    linked = read(file_for(key.split("-")[0], "links"))["links"][example["forecast"]][0]
    assert example["case"] == key and example["effect"] == effect and example["spans"] == 1
    assert len(example["resultTracePrefix"]) >= 8 and linked.startswith(example["resultTracePrefix"])
    for field in ("hurtLookup", "delayLookup"):
        if field not in evidence:
            continue
        hurt = evidence[field]
        key, effect = forecasts[hurt["forecast"]]
        link = read(file_for(key.split("-")[0], "links"))["links"][hurt["forecast"]][0]
        assert hurt["case"] == key and hurt["effect"] == effect == "hurt" and hurt["spans"] == 1
        assert len(hurt["resultTracePrefix"]) >= 8 and link.startswith(hurt["resultTracePrefix"])
    if evidence.get("evening") and waves == list(WAVES):
        assert {"twinLookup", "hurtLookup", "recovery"} <= evidence.keys()
    if "twinLookup" in evidence:
        compare_inputs(evidence["twinLookup"])
    if "recovery" in evidence:
        recovery = evidence["recovery"]
        wave = recovery["wave"]
        source = read(file_for(wave, "picks"))
        trace = recovery["trace"]
        assert wave in waves and trace in forecasts
        run, = [row for row in source["runs"] if row["trace"] == trace]
        assert recovery["status"] == [503, 200]
        assert recovery["before"] == [run["spans"]["BOARD"][0][:8]]
        assert recovery["packet"] == "0280" and recovery["retriedSpans"] == 6
        assert recovery["retriedAt"] == receipts[wave + "-forecast"]["last"]
        assert sorted(recovery["after"]) == sorted(t[0][:8] for t in run["spans"].values())
        assert len(recovery["after"]) == len(recovery["before"]) + recovery["retriedSpans"]
        patterns = Counter(r["pattern"] for r in source["runs"])
        assert recovery["patternsAfter"] == dict(patterns)
        patterns[run["pattern"]] -= 1
        assert recovery["patternsBefore"] == dict(patterns)
    return dict(accepted_envelopes=sum(r["accepted"] for r in receipts.values()),
                spans=sum(u["spans"] for u in summary.values()), explore=actual, example=example)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--file", type=Path, default=EVIDENCE / "explore.json")
    args = p.parse_args()
    if not __debug__:
        p.error("Run without -O to enable all checks")
    print(json.dumps(compare(args.file), indent=2))


if __name__ == "__main__":
    main()
