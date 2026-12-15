"""The local text-only kiosk. Emit the exact lexicons and timetable for the browser."""
from datetime import datetime
import json
from pathlib import Path
import re
import unicodedata

import service_context as context
import signal_gate as first
from timetable import CALLS, FARES, WINDOW, run_tool

ASSET = Path(__file__).with_name("docs") / "counter.json"
# Expand common shorthand before testing the two sides of a station name.
ALIASES = {
    "stn": "station", "sta": "station", "nxt": "next", "trn": "train",
    "tix": "ticket", "tkt": "ticket", "outta": "out of", "pls": "please",
}
ALONE = re.compile(r"\bfor (?:(?:just|only) )?(?:myself|me alone|me only|one person only)\b")
HERE = re.compile(r"\b(?:got to|came to|arrived at|arrived in|made it to|reached) (pier|mill|hill)\b(?=[,.;:!?])")
CONDITION = re.compile(
    r"\b(?:if (?:i|we) (?:miss|skip|lose|don t catch|cannot catch|can t catch)|"
    r"next (?:one|train) after|after (?:that|this|the next) (?:one|train)|"
    r"the one after|following (?:train|service)|instead of this one|"
    r"two (?:trains|departures) from now|not the next|other than the next)\b"
)
TICKET = re.compile(r"\b([a-z]+) tickets?\b")
QUALIFIERS = frozenset("""
a my the one rail railway train metro transit adult standard regular normal basic
ordinary single way passenger entry your that this oneperson per each fare price
is for at of or on to s what does any how much cost next station travel base
full usual rider individual outbound just it would first need cheapest
""".split()) | first.STOPS


def normalize(question):
    text = unicodedata.normalize("NFKD", question).lower().strip()
    text = re.sub(r"\b[a-z]+\b", lambda m: ALIASES.get(m[0], m[0]), text)
    text = ALONE.sub("for me", text)
    text = HERE.sub(r"at \1", text)
    # Remove adjacent greetings even if they share a punctuation boundary.
    while True:
        shorter = context.SOCIAL.sub(" ", text).strip()
        if shorter == text:
            return text
        text = shorter


def check(question):
    line = normalize(question)
    gate = context.check(line)
    if not gate.routes:
        return gate
    tokens = " ".join(first.words(line))
    if CONDITION.search(tokens):
        return first.Admission("conditional")
    if any(noun not in QUALIFIERS for noun in TICKET.findall(line)):
        return first.Admission("ticket_type")
    return gate


def decide(question):
    gate = check(question)
    if not gate.routes or not gate.text:
        return None
    return gate.routes[int(gate.text < 0)]


def ask(question, when):
    route = decide(question)
    if not route:
        return dict(action=None, choice="ASK")
    result = run_tool(route, datetime.fromisoformat(when), "direct")
    if "cents" in result:
        return dict(action=route, choice=f"{result['cents']} cents")
    return dict(action=route, choice=next((r["train"] for r in result["departures"]), "NONE"))


def export():
    sets = dict(QUALIFIERS=sorted(QUALIFIERS))
    patterns = dict(ALONE=ALONE.pattern, HERE=HERE.pattern, CONDITION=CONDITION.pattern,
                    TICKET=TICKET.pattern)
    for source in (first, context):
        for name, value in vars(source).items():
            if not name.isupper():
                continue
            if isinstance(value, frozenset):
                sets[name] = sorted(value)
            elif isinstance(value, re.Pattern):
                patterns[name] = value.pattern
    return dict(aliases=ALIASES, sets=sets, patterns=patterns, prices=FARES,
                window=int(WINDOW.total_seconds() / 60),
                calls=[dict(station=c.station, **c.row) for c in CALLS])


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", action="store_true")
    parser.add_argument("--when", default="2026-12-18 00:04")
    parser.add_argument("question", nargs="?")
    args = parser.parse_args()
    if args.export:
        ASSET.write_text(json.dumps(export(), separators=(",", ":")) + "\n")
    elif args.question:
        print(ask(args.question, args.when))
    else:
        parser.error("Enter a question, or use --export to build the browser data.")
