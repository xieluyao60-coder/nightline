"""Answer the same board in both directions. No timetable sorting or arrival arithmetic."""
from answer_policy import MODEL, prompt, resolve
from rail_policy import SYSTEM, VIEWS, decode, request

# Helsinki winter time, public windows begin at 18:00 and 18:30.
EVENING = {"e1": "2026-12-15T16:00:00Z", "e2": "2026-12-15T16:30:00Z"}
TASKS = ("original", "earlier", "later")


def offer(task, table, view):
    if task not in TASKS or view not in range(4):
        raise ValueError("Unknown question or layout")
    if task == "original":
        return SYSTEM, request(table, view), ("A", "B")
    system, user, allowed = prompt("time", table, view)
    return system.replace("earlier", task), user.replace("earlier", task), allowed


def sequence(index):
    """Rotate both the first question and the first layout between boards."""
    for i in range(3):
        task = (index + i) % 3
        for j in range(4):
            yield TASKS[task], (index + task + j) % 4


def tag(task, view):
    return task + "." + VIEWS[view]


def readout(table, replies):
    """One physical choice per view. No other view can help with this one."""
    labels = "".join(replies[tag("original", v)]["text"] for v in range(4))
    result = {"original": list(decode(labels)), "earlier": [], "later": [], "contrast": []}
    for v in range(4):
        margins = []
        for task in ("earlier", "later"):
            row = replies[tag(task, v)]
            margins.append(row["margin"])
            result[task].append(resolve("time", table, v, row["text"], row["finish"], row["margin"]))
        a, b = margins
        # The log probability of the first row minus that of the second. A positive
        # difference between the two questions favors the first row for "earlier".
        contrast = None
        if result["earlier"][v] is not None and result["later"][v] is not None and a != b:
            contrast = (v & 1) ^ int(a < b)
        result["contrast"].append(contrast)
    return result


def responds(picks):
    a, b = picks["earlier"], picks["later"]
    return [x is not None and y is not None and x != y for x, y in zip(a, b)]
