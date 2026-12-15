"""Join a public pre-departure board to the later Fintraffic actuals, without an LLM."""
from hashlib import sha256

from rail_board import CREDIT, cases, commercial, epoch, instant, read, write
from rail_policy import decode, rules


def outcome(ride, train):
    """Only observed times count. Match the train, row offsets and advertised trip."""
    result = dict(status="missing", left=None, reached=None, version=None)
    if train is None:
        return result
    rows = train["timeTableRows"]
    result["version"] = train["version"]
    if train["cancelled"]:
        result["status"] = "cancelled"
        return result
    if len(rows) <= ride["reach"] or train["commuterLineID"] != ride["line"]:
        result["status"] = "changed"
        return result
    d, a = rows[ride["leave"]], rows[ride["reach"]]
    if d["cancelled"] or a["cancelled"]:
        result["status"] = "cancelled"
        return result
    for row, kind, name, when in [(d, "DEPARTURE", "origin", "dep"), (a, "ARRIVAL", "stop", "arr")]:
        if (row["type"] != kind or row["stationShortCode"] != ride[name] or not commercial(row)
                or instant(row, "scheduledTime") != ride[when]):
            result["status"] = "changed"
            return result
    depart, arrive = instant(d, "actualTime"), instant(a, "actualTime")
    result.update(left=depart, reached=arrive)
    if depart and arrive:
        result["status"] = "observed" if depart < arrive else "invalid"
    return result


def join(board, trains):
    by_number = {(r["departureDate"], r["trainNumber"]): r for r in trains}
    needed = {r[side] for r in board["races"] for side in ("left", "right")}
    return {r["id"]: outcome(r, by_number.get((r["date"], r["number"])))
            for r in board["offers"] if r["id"] in needed}


def settle(rides, facts, sealed):
    calls = [facts[r["id"]] for r in rides]
    for call in calls:
        if call["status"] != "observed":
            return dict(status=call["status"], loss=None)
    if any(t <= sealed for t in [*(r["dep"] for r in rides), *(c["left"] for c in calls)]):
        return dict(status="late_seal", loss=None)
    times = [r["reached"] for r in calls]
    return dict(status="observed", loss=[t - min(times) for t in times])


def summarize_run(row, result):
    """One delayed label per prediction root. Unresolved pairs never earn a win."""
    loss = result["loss"]
    if loss is None:
        return dict(effect="unresolved", before="unknown", after="unknown", all_four=False)
    old, new = loss[row["proposed"]], loss[row["choice"]]
    if old > new:
        effect = "helped"
    elif old < new:
        effect = "hurt"
    else:
        effect = "tie" if row["revised"] else "unchanged"
    return dict(effect=effect, before="later" if old else "first", after="later" if new else "first",
                all_four=all(loss[p] == 0 for p in decode(row["labels"])))


def grade(board, predictions, facts, created):
    index = {k: settle(pair, facts, epoch(created)) for k, pair in cases(board)}
    for k, pair in cases(board):
        controls = predictions["controls"][k]
        assert all(controls[arm] == v for arm, v in rules(pair).items())
    return index


def measure(paths, proof, source, output):
    board_path, picks_path = paths
    board, picks = read(board_path), read(picks_path)
    assert picks["source"] == sha256(board_path.read_bytes()).hexdigest()
    assert board["wave"] == picks["wave"] == proof["wave"]
    data, meta = source
    facts = join(board, data)
    scores = grade(board, picks, facts, proof["createdAt"])
    final = dict(credit=CREDIT, wave=board["wave"], seal=proof, source=meta,
                 picks=sha256(picks_path.read_bytes()).hexdigest(), facts=facts, scores=scores)
    write(output, final)
    return final
