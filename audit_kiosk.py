"""Did the small client answer in time? A separate clock for exactly the same pairs."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

from answer_policy import WINDOWS
from audit_rail import MORNING, MORNING_PLAN, REPO, check_board, digest, file_for, metrics, valid_hash
from rail_board import EVIDENCE, cases, epoch, read
from rail_policy import rules
from rail_score import settle

KIOSK_PLAN = "142e175472dc86067cbb6b3824a497cccf1b9f40"  # The public decision function and the delivery rule.


def verify(wave, proof, *, commits=False):
    path = file_for(wave, "board")
    board, kiosk = read(path), read(file_for(wave, "kiosk"))
    check_board(board)
    assert wave in WINDOWS + MORNING and board["wave"] == kiosk["wave"] == wave
    assert kiosk["source"] == digest(path) and kiosk["credit"] == board["credit"]
    assert proof["conclusion"] == "success" and proof["status"] == "completed"
    assert proof["url"] == REPO + f"/actions/runs/{proof['databaseId']}"
    assert valid_hash(proof["headSha"], 40)
    if commits:
        root = EVIDENCE.parent.parent
        subprocess.run(["git", "merge-base", "--is-ancestor", KIOSK_PLAN, proof["headSha"]], cwd=root, check=True)
        if wave in MORNING:
            subprocess.run(["git", "merge-base", "--is-ancestor", MORNING_PLAN, proof["headSha"]],
                           cwd=root, check=True)
        for f in (path, file_for(wave, "kiosk"), root / "docs/arrivals.js", root / "publish_board.cjs"):
            version = subprocess.check_output(["git", "show", proof["headSha"] + ":" +
                                               f.relative_to(root).as_posix()], cwd=root)
            assert f.read_bytes() == version
            if f.suffix in (".js", ".cjs"):
                assert version == subprocess.check_output(["git", "show", KIOSK_PLAN + ":" +
                                                           f.relative_to(root).as_posix()], cwd=root)
    posted = epoch(proof["createdAt"])
    last = max(epoch(m["received"]) for m in board["feeds"].values())
    assert last <= posted
    pairs = dict(cases(board))
    assert set(kiosk["picks"]) == set(pairs)
    for key, rides in pairs.items():
        r = kiosk["picks"][key]
        arrivals = [x["eta"] or x["arr"] for x in rides]
        gap = abs(arrivals[0] - arrivals[1])
        assert r == dict(winner=rules(rides)["clock"], gap=gap, close=gap <= 120)
    return dict(count=len(pairs), seconds_to_publish=posted-last, seconds_to_window=epoch(board["start"])-posted,
                proof=proof, hashes={"board": digest(path), "kiosk": digest(file_for(wave, "kiosk"))})


def score(waves=WINDOWS, *, commits=False):
    morning = all(w in MORNING for w in waves)
    assert waves and (morning or all(w in WINDOWS for w in waves))
    receipts = read(EVIDENCE / ("morning-kiosk.json" if morning else "kiosk-receipts.json"))
    batches, status, losses, close, far = {}, Counter(), [], [], []
    for w in waves:
        proof = receipts[w]
        record = batches[w] = verify(w, proof, commits=commits)
        source = read(file_for(w, "results"))
        assert source["wave"] == w and epoch(proof["createdAt"]) < epoch(source["source"]["served"])
        board = read(file_for(w, "board"))
        picks = read(file_for(w, "kiosk"))["picks"]
        same = read(file_for(w, "picks"))["controls"]
        for key, rides in cases(board):
            decision = picks[key]
            assert same[key]["clock"] == decision["winner"]
            evaluation = settle(rides, source["facts"], epoch(proof["createdAt"]))
            status[evaluation["status"]] += 1
            cost = evaluation["loss"]
            excess = cost[decision["winner"]] if cost is not None else None
            losses.append(excess)
            (close if decision["close"] else far).append(excess)
        assert len(picks) == record["count"]
    return dict(batches=batches, outcomes=dict(status), total=metrics(losses), close=metrics(close), far=metrics(far))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commits", action="store_true")
    parser.add_argument("--wave", action="append", choices=WINDOWS)
    parser.add_argument("--pending", type=Path, help="Check just a single pre-departure receipt")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Enable all checks by running without -O")
    if args.pending:
        if len(args.wave or []) != 1:
            parser.error("Use --wave with one identifier for a pending receipt")
        result = verify(args.wave[0], read(args.pending), commits=args.commits)
    else:
        result = score(args.wave or WINDOWS, commits=args.commits)
    print(json.dumps(result, indent=2))
