"""Validate the held-out bank without importing any routing system or ML framework."""
import ast
from collections import Counter
import json
from pathlib import Path
import re
import unicodedata

from pairs import cases as original
from signal_dev import training
from study_cases import STOPS, trials, Trial
from timetable import Case, CASES

ROOT = Path(__file__).parent
BANK = ROOT / "signal_cases.json"
FAMILIES = ("products", "amenities", "names", "limits", "context", "speech")
# These keys are hand checked against the fictional timetable, independent of run_tool.
TIMES = {
    "Pier": (("2026-12-18 00:04", "MOSS"), ("2026-12-18 00:18", "CROW"),
             ("2026-12-18 01:14", "LARK"), ("2026-12-18 23:58", "OAK")),
    "Mill": (("2026-12-18 23:30", "SOOT"), ("2026-12-18 23:54", "ROSE")),
    "Hill": (("2026-12-31 23:59", "LIME"), ("2027-01-01 00:00", "LIME"),
             ("2027-01-01 00:01", "NONE")),
}
PRICE = {name: price for name, _, _, price in STOPS}


def template(question):
    line = unicodedata.normalize("NFKD", question).lower()
    return tuple("@" if w.title() in TIMES else w for w in re.findall("[a-z0-9]+", line))


def development():
    lines = [t.case.question for t in (*trials(), *original())]
    lines.extend(q for q, _, _ in training())
    lines.extend(c.question for c in CASES)
    for rows in json.loads((ROOT / "intent_examples.json").read_text()).values():
        lines.extend(rows)
    for path in (ROOT / "test_signal.py", ROOT / "test_scope.py", ROOT / "test_routing.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and "@" in template(node.value):
                lines.append(node.value)
    return {template(q) for q in lines}


def parse(bank):
    """Each row contains an intent, a stop, a clock index and the two full prompts."""
    if tuple(bank) != FAMILIES:
        raise ValueError("Missing or reordered family")
    result, seen = [], development()
    ideal = Counter({(v, s): 2 for v in ("NEXT", "FARE") for s in TIMES})
    for group in FAMILIES:
        if Counter((r[0], r[1]) for r in bank[group]) != ideal:
            raise ValueError(f"Unbalanced {group}")
        for i, (verb, stop, slot, yes, no) in enumerate(bank[group], 1):
            if type(slot) is not int or not 0 <= slot < len(TIMES[stop]):
                raise ValueError("Bad time key")
            when, departure = TIMES[stop][slot]
            pair = f"{group}-{i:02}"
            if "@" not in template(yes) or not re.search(rf"\b{stop}\b", yes, re.I):
                raise ValueError(f"Missing exact supported stop in {pair}")
            for suffix, q in (("a", yes), ("b", no)):
                form = template(q)
                if not form or form in seen:
                    raise ValueError(f"Empty or repeated template in {pair}{suffix}")
                seen.add(form)
                target = f"{verb} {stop.upper()}" if suffix == "a" else None
                expected = (departure if verb == "NEXT" else PRICE[stop]) if target else None
                item = Case(pair + suffix, pair, when, q, expected)
                result.append(Trial(item, "supported" if target else "control", pair, target))
    return result


def cases():
    return parse(json.loads(BANK.read_text(encoding="utf-8")))


if __name__ == "__main__":
    rows = cases()
    print(len(rows), "new questions,", len(development()), "distinct development forms")
    print(Counter(r.case.expected for r in rows))
