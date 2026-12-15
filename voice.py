"""Replay public Let's Go annotations locally. No recording, speech service or network."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re

REV = "8e7a60c0e20ef5550d0f653475875b3faed8999e"
REPO = "https://github.com/DialRC/LetsGoDataset"
SOURCE = f"{REPO}/blob/{REV}/annotations/letsgo_transcript_2008_2009_v4.csv"
DIGEST = "09afa654a6d98ef1411be777deda245044b28d7f19bb6fcfb41929c17c1ed5d6"
CREDIT = "Let's Go Database, Carnegie Mellon University © 2010–2011. Aggregate replay of annotations."
PERIODS = {"explore": ("200810", "200903"), "validate": ("200904", "200906"),
           "holdout": ("200907", "200909")}
AFFIRM = frozenset({"yes", "correct", "yeah", "yep", "right", "that is correct", "yes please"})
PHRASES = {
    "now": "NOW", "right now": "NOW",
    "next bus": "NEXT", "the next bus": "NEXT", "when is the next bus": "NEXT",
    "when's the next bus": "NEXT", "i'd like the next bus": "NEXT", "id like the next bus": "NEXT",
    "i want the next bus": "NEXT", "next": "NEXT", "when is the next": "NEXT",
    "next one": "NEXT", "next available": "NEXT", "the next": "NEXT",
    "previous bus": "PREVIOUS", "the previous bus": "PREVIOUS", "previous": "PREVIOUS",
    "when is the previous bus": "PREVIOUS", "when is the previous": "PREVIOUS",
    "when's the previous bus": "PREVIOUS",
}
ARMS = ("direct", "confirm_now", "context")


def normalize(value):
    # Do not strip numbers, locations, filler words, tags or internal punctuation.
    return value.strip().casefold()


def dispatch(asr, prior_affirmed, arm):
    """Only recognised input and one bit of history are available to the gate."""
    if arm not in ARMS:
        raise ValueError("Unknown listening rule")
    if asr == "now" and (arm == "confirm_now" or (arm == "context" and not prior_affirmed)):
        return "CONFIRM"
    return PHRASES.get(asr, "NONE")


def source_rows(path, phase):
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Input differs from the pinned public annotation file")
    a, b = PERIODS[phase]
    grouped = defaultdict(list)
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            match = re.fullmatch(r"\./(\d{8})/(\d{3})/(\d{3})\.raw", row["id"])
            if not match:
                raise ValueError("Unexpected identifier shape")
            day, group, turn = match.groups()
            if a <= day[:6] <= b:
                grouped[day, group].append((int(turn), normalize(row["asr_output"]),
                                            row["label"], normalize(row["crowd_transcript"])))
    for (day, _), rows in sorted(grouped.items()):
        if len({r[0] for r in rows}) != len(rows):
            raise ValueError("Duplicate recording within a call")
        yield day[:6], sorted(rows)


def reference(label, transcript):
    if label == "nonunderstandable":
        return "UNKNOWN"
    if label not in {"understandable_correct", "understandable_incorrect"}:
        raise ValueError("Unknown transcript label")
    return PHRASES.get(transcript, "NO" if transcript == "no" else "OTHER")


def events(rows):
    previous_affirmed, last = False, None
    for pos, asr, label, transcript in rows:
        gap = last is not None and pos != last + 1
        adjacent_yes = previous_affirmed and not gap
        response = {arm: dispatch(asr, adjacent_yes, arm) for arm in ARMS}
        yield dict(heard=PHRASES.get(asr, "OTHER"), bare=asr == "now", prior=adjacent_yes,
                   gap=gap, ref=reference(label, transcript),
                   response=response)
        previous_affirmed = asr in AFFIRM
        last = pos


def summarize(calls):
    total, bare = Counter(), Counter()
    arms = {arm: Counter() for arm in ARMS}
    for rows in calls:
        total["calls"] += 1
        seen = False
        for e in events(rows):
            total["turns"] += 1
            ref = e["ref"]
            supported = ref in {"NEXT", "PREVIOUS", "NOW"}
            total["reference_commands"] += int(supported)
            total["unintelligible"] += int(ref == "UNKNOWN")
            if e["bare"]:
                seen = True
                bare["turns"] += 1
                bare["gaps"] += int(e["gap"])
                bare["after_affirm" if e["prior"] else "elsewhere"] += 1
                bare[ref] += 1
                if e["prior"]:
                    bare["affirm_" + ref] += 1
            for arm, choice in e["response"].items():
                c = arms[arm]
                if choice == "CONFIRM":
                    c["prompt"] += 1
                    c["correct_deferred"] += int(ref == "NOW")
                elif choice != "NONE":
                    c["executed"] += 1
                    c["match"] += int(choice == ref)
                    c["no_as_action"] += int(ref == "NO")
                    c["unintelligible_as_action"] += int(ref == "UNKNOWN")
                    if e["bare"]:
                        c["now_executed"] += 1
                        c["now_match"] += int(ref == "NOW")
                        c["no_as_now"] += int(ref == "NO")
                        c["unknown_as_now"] += int(ref == "UNKNOWN")
        bare["calls"] += int(seen)
    return dict(population=dict(total), bare_now=dict(bare), arms={k: dict(v) for k, v in arms.items()})


def replay(path, phase):
    by_month = defaultdict(list)
    for month, rows in source_rows(path, phase):
        by_month[month].append(rows)
    return dict(credit=CREDIT, source=SOURCE, license=f"{REPO}/blob/{REV}/LICENSE",
                sha256=DIGEST, period=phase, months={m: summarize(v) for m, v in by_month.items()},
                **summarize(call for group in by_month.values() for call in group))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("phase", choices=PERIODS)
    args = p.parse_args()
    print(json.dumps(replay(args.csv, args.phase), indent=2, sort_keys=True, ensure_ascii=False))
