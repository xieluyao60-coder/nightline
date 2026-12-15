"""Three alternate interfaces for one small model. No clock comparison in this module."""
import re

MODEL = "Qwen3-0.6B-4bit"
WINDOWS = ("w3", "w4", "w5", "w6")
ARMS = ("letter", "time", "free")
LIMIT = {"letter": 10, "time": 10, "free": 32}
SYSTEM = {
    "letter": "Write the letter of the earlier of the two arrivals, nothing else.",
    "time": "Write the earlier of the two times, nothing else.",
}
STAMP = re.compile(r"(?<!\d)(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?!\d)")


def options(table, view):
    """Give the model two arrival clocks. No departures, durations or computed winners."""
    return [(i, "AB"[i ^ (view >> 1)], table[i]["arrive"])
            for i in (view & 1, 1 - (view & 1))]


def prompt(arm, table, view):
    if arm not in ARMS or view not in range(4):
        raise ValueError("Unknown arm or view")
    rows = options(table, view)
    words = [f"{label} arrives at {t}." for _, label, t in rows]
    letter = arm == "letter"
    words.append("The earlier train is" if letter else "The earlier time is")
    offered = tuple(label if letter else t for _, label, t in rows)
    return SYSTEM["letter" if letter else "time"], "\n".join(words), offered


def resolve(arm, table, view, text, finish, margin):
    """Match the reply to one physical train by equality. Abstentions never earn credit."""
    if finish != "stop":
        return None
    if arm == "free":
        matches = STAMP.findall(text)
        if len(matches) != 1:
            return None
        text = matches[0]
    elif not margin:  # Equal scores and identical menu entries both abstain.
        return None
    matches = [idx for idx, label, clock in options(table, view)
               if text == (label if arm == "letter" else clock)]
    return matches[0] if len(matches) == 1 else None


def scores(choices, loss):
    """Compare picks against either set of labels after inference."""
    assert len(choices) == 4
    hits = [choice is not None and loss is not None and loss[choice] == 0 for choice in choices]
    return dict(normal=hits[0], all_four=all(hits), correct=sum(hits),
                consistent=None not in choices and len(set(choices)) == 1, invalid=choices.count(None))
