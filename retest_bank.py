"""Validate a second bank against both development material and the earlier test."""
import ast
from dataclasses import replace
import json
import re

from signal_bank import ROOT, TIMES, PRICE, cases as first, parse, template

NEW = ROOT / "retest_cases.json"
STATIONS = tuple(TIMES)
PATTERN = re.compile(r"\b(Pier|Mill|Hill)\b", re.I)


def prior():
    used = {template(t.case.question) for t in first()}
    for node in ast.walk(ast.parse((ROOT / "test_retest.py").read_text())):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and "@" in template(node.value):
            used.add(template(node.value))
    return used


def cases():
    samples = parse(json.loads(NEW.read_text()))
    if prior().intersection(template(t.case.question) for t in samples):
        raise ValueError("Reused a first-test or development question")
    return samples


def rotate(bank, amount):
    """Move *all* known slots together. The answer changes, including the clock."""
    if amount not in (1, 2):
        raise ValueError("Expected one of the two alternative stops")

    def change(stop):
        return STATIONS[(STATIONS.index(stop.title()) + amount) % len(STATIONS)]

    def token(match):
        original = match.group()
        result = change(original)
        if original.islower():
            return result.lower()
        return result.upper() if original.isupper() else result

    for yes, no in zip(bank[::2], bank[1::2]):
        verb, old = yes.route.split()
        station = change(old)
        index = [clock for clock, _ in TIMES[old.title()]].index(yes.case.when)
        when, train = TIMES[station][index % len(TIMES[station])]
        for trial in (yes, no):
            target = f"{verb} {station.upper()}" if trial.route else None
            expected = (train if verb == "NEXT" else PRICE[station]) if target else None
            item = replace(trial.case, question=PATTERN.sub(token, trial.case.question),
                           when=when, expected=expected)
            yield replace(trial, case=item, route=target)


if __name__ == "__main__":
    samples = cases()
    print(len(samples), "new questions,", len(prior()), "additional protected forms")
    for amount in (1, 2):
        print("Offline station rotation", amount, len(list(rotate(samples, amount))))
