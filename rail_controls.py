"""Local sensitivity check on window one. No Sentry SDK calls and no observed labels."""
import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from time import time
from zoneinfo import ZoneInfo

from fleet import FLEET as ORIGINAL, verify_directory
from local_model import LocalModel
from rail_board import CREDIT, EVIDENCE, NAMES, cases, epoch, read, utc, write
from rail_policy import SYSTEM, pattern, request, timetable

CHECKS = ("Qwen3-0.6B-4bit", "Qwen3-8B-4bit")
PANELS = ("plain", "local_menu", "local_plain")
REGISTRY = {**ORIGINAL, **read(EVIDENCE / "extra.json")}
LOCAL = ZoneInfo("Europe/Helsinki")


def prompt(panel, rides, base, view):
    """Change one package of real-world details. Don't reveal train identities or labels."""
    if panel not in PANELS:
        raise ValueError("Unknown panel")
    table = timetable(rides, base)
    system = SYSTEM
    if panel == "plain":
        return system, request(table, view)

    def local(t):
        return datetime.fromtimestamp(t, LOCAL).strftime("%H:%M:%S")

    x = rides[0]
    a, b = NAMES[x["origin"]], NAMES[x["stop"]]
    for row, ride in zip(table, rides):
        row.update(leave=local(ride["etd"] or ride["dep"]), arrive=local(ride["eta"] or ride["arr"]))
    return system.replace("Hill", b), request(table, view).replace("Hill", b).replace("Pier", a)


def invoke(model, panel, rides, base, view):
    system, content = prompt(panel, rides, base, view)
    menu = ("A", "B") if panel == "local_menu" else None
    reply = model.chat(system, [{"role": "user", "content": content}], allowed=menu)
    label = reply["text"] if reply["text"] in ("A", "B") else "?"
    return [label, reply["input"], reply["output"]]


def run(board_file, directories):
    board = read(board_file)
    if board["wave"] != "w1":
        raise ValueError("The planned sensitivity analysis uses the entire first window")
    start, began = epoch(board["start"]), utc(time())
    records = {}
    for name in CHECKS:
        print(name, flush=True)
        verify_directory(name, directories[name], manifest=REGISTRY)
        model = LocalModel(directories[name])
        model.chat(None, [{"role": "user", "content": "Reply A or B."}], allowed=("A", "B"))
        data = records[name] = {}
        for i, (key, rides) in enumerate(cases(board)):
            panels = data[key] = {}
            for j in range(len(PANELS)):
                panel = PANELS[(j + i) % len(PANELS)]
                replies = [invoke(model, panel, rides, start, v) for v in range(4)]
                panels[panel] = dict(labels="".join(r[0] for r in replies),
                                     tokens=[r[1:] for r in replies])
        del model
    return dict(credit=CREDIT, source=sha256(board_file.read_bytes()).hexdigest(),
                began=began, finished=utc(time()), runs=records)


def summary(result, picks):
    base = {(r["model"], r["key"]): r["labels"] for r in picks["runs"]}
    assert result["source"] == picks["source"] and list(result["runs"]) == list(CHECKS)
    totals = {}
    for name, sessions in result["runs"].items():
        assert set(sessions) == set(picks["controls"])
        counts = {}
        for panel in ("original", *PANELS):
            c = Counter()
            for key, record in sessions.items():
                assert set(record) == set(PANELS)
                original = base[name, key]
                if panel == "original":
                    labels = original
                else:
                    labels = record[panel]["labels"]
                    assert len(labels) == len(record[panel]["tokens"]) == 4
                    assert all(x > 0 and 0 < y <= 10 for x, y in record[panel]["tokens"])
                    assert set(labels) <= set("AB?")
                c["pairs"] += 1
                c["invalid_replies"] += labels.count("?")
                c["identical_predictions"] += labels == original
                c["complete"] += "?" not in labels
                c["same_letters"] += sum(a == b for a, b in zip(labels, original))
                c[pattern(labels) if "?" not in labels else "invalid"] += 1
            counts[panel] = dict(c)
        totals[name] = counts
    return totals


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--paths", type=Path)
    p.add_argument("--weights", type=Path, default=Path("out/fleet"))
    p.add_argument("--out", type=Path, default=Path("out/rail/controls.json"))
    p.add_argument("--audit", action="store_true")
    args = p.parse_args()
    if args.audit:
        runs = read(EVIDENCE / "controls.json")
    else:
        paths = read(args.paths) if args.paths else {}
        dirs = {n: Path(paths.get(n, args.weights / n)) for n in CHECKS}
        runs = run(EVIDENCE / "w1-board.json", dirs)
        write(args.out, runs)
    print(json.dumps(summary(runs, read(EVIDENCE / "w1-picks.json")), indent=2))
