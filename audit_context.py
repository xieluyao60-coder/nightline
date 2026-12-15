"""Post hoc outcome analysis of the previously published window-one prompt controls."""
import argparse
import json
import subprocess

from audit_evening import receipt
from audit_rail import check_wave
from rail_board import EVIDENCE, cases, epoch, read
from rail_controls import PANELS, summary
from rail_score import settle


def compare(commits=False):
    board, picks, observed, _, groups, _ = check_wave("w1", commits=commits)
    controls = read(EVIDENCE / "controls.json")
    receipts = read(EVIDENCE / "controls-receipts.json")
    base = receipt(receipts["plan"], ["RAIL_CONTROLS.md", "rail_controls.py"], commits)
    seal = receipt(receipts["predictions"], ["RAIL_CONTROLS.md", "rail_controls.py",
                   "evidence/rail/w1-board.json", "evidence/rail/controls.json"], commits)
    assert base < epoch(controls["began"]) <= epoch(controls["finished"]) <= seal
    if commits:
        subprocess.run(["git", "merge-base", "--is-ancestor", receipts["plan"]["headSha"],
                        receipts["predictions"]["headSha"]], cwd=EVIDENCE.parent.parent, check=True)
    panels = summary(controls, picks)
    for model, trials in controls["runs"].items():
        assert set(trials) == set(groups)
        for panel in ("original", *PANELS):
            n, wins, all_four = 0, [0]*4, 0
            for key, rides in cases(board):
                row = observed["scores"][key] if panel == "original" else settle(rides, observed["facts"], seal)
                labels = (groups[key][model] if panel == "original" else trials[key][panel])["labels"]
                hit = []
                for v, letter in enumerate(labels):
                    ok = (letter in "AB" and row["loss"] is not None and
                          row["loss"]["AB".index(letter) ^ (v >> 1)] == 0)
                    hit.append(ok)
                    wins[v] += ok
                all_four += all(hit)
                n += row["loss"] is not None
            panels[model][panel].update(observed=n, correct_by_layout=wins, correct_in_all=all_four)
    return panels


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commits", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run without -O to enable all checks")
    print(json.dumps(compare(args.commits), indent=2))
