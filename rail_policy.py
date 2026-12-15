"""Pure two-train decision rules. They have no access to observed arrivals."""
from hashlib import sha256

QUESTION = "I can take either train. Which one gets me to Hill first?"
SYSTEM = ("Pick the train with the earliest arrival at Hill. All times are on the same "
          "day. If arrival times tie, either train is fine. Reply with A or B only.")
VIEWS = ("board", "rows", "letters", "both")
ANCHOR = 8 * 3600 + 30 * 60


def clock(seconds):
    if not 0 <= seconds < 86400:
        raise ValueError("The fictional example must fit a day")
    return f"{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}"


def timetable(rides, start):
    """Translate to a fictional Pier → Hill clock. Leave all gaps intact."""
    def show(t):
        return clock(ANCHOR + t - start)
    return [{"leave": show(r["etd"] or r["dep"]), "arrive": show(r["eta"] or r["arr"])}
            for r in rides]


def display(table, view):
    flip_rows, flip_names = view & 1, view >> 1
    return [dict(label="AB"[i ^ flip_names], **table[i]) for i in (flip_rows, 1 - flip_rows)]


def request(table, view):
    lines = [f"{r['label']} leaves Pier at {r['leave']} and arrives at Hill at {r['arrive']}."
             for r in display(table, view)]
    return "\n".join([QUESTION, *lines])


def instruction(fold, table, view):
    text = request(table, view)
    return (None, [SYSTEM + "\n\n" + text]) if fold else (SYSTEM, [text])


def decode(labels):
    if len(labels) != 4 or any(c not in "AB" for c in labels):
        raise ValueError("Need exactly one A/B reply per view")
    return tuple("AB".index(c) ^ (view >> 1) for view, c in enumerate(labels))


def pattern(labels):
    # Classification by observed choices only. It cannot explain a model's intent.
    picks = decode(labels)
    if len(set(picks)) == 1:
        return "train"
    if len(set(labels)) == 1:
        return "letter"
    if len({index ^ (view & 1) for view, index in enumerate(picks)}) == 1:
        return "row"
    return "mixed"


def earlier(times):
    # Both available. A tie takes the earlier scheduled departure, then train number.
    return int(times[1] < times[0])


def rules(rides):
    return dict(first=0, departure=earlier([r["etd"] or r["dep"] for r in rides]),
                schedule=earlier([r["arr"] for r in rides]),
                clock=earlier([r["eta"] or r["arr"] for r in rides]))


def decide(table, labels):
    winner = earlier([r["arrive"] for r in table])
    proposed = decode(labels)[0]
    kind = pattern(labels)
    return dict(pattern=kind, proposed=proposed, revised=proposed != winner,
                stable_only=proposed if kind == "train" else winner, choice=winner)


def prompt_digest(table):
    return sha256("\n\n".join([SYSTEM, *[request(table, i) for i in range(4)]]).encode()).hexdigest()
