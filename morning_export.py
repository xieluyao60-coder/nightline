"""Build the morning replay. The single illustrated pair was chosen after the first window."""
import json
from collections import Counter

from audit_morning import audit
from audit_rail import MODELS, MORNING, collect, explain, file_for
from rail_board import EVIDENCE, read
from rail_score import summarize_run
from rail_policy import VIEWS
from audit_repeats import route, weight

MODEL = "Qwen3-8B-4bit"
EXAMPLE = "810d255326f24aae995ce775c74cbcc1"


def contrast(items):
    """Read letter identities directly instead of calling the scorer a second time."""
    counts = Counter()
    by_view = [0] * 4
    for item in items:
        letters = item["models"][MODEL]["labels"]
        counts["same_letter"] += letters[0] == letters[2]
        if item["score"]["loss"] is None:
            counts["unresolved"] += 1
            continue
        times = [f["reached"] for f in item["facts"]]
        hits = []
        # Reversing rows leaves their names intact. Views 3 and 4 exchange train names.
        for i, names in enumerate(("AB", "AB", "BA", "BA")):
            ride = names.index(letters[i])
            hits.append(times[ride] == min(times))
            by_view[i] += int(hits[-1])
        counts["all_four"] += all(hits)
        counts["lost"] += hits[0] and not hits[2]
        counts["gained"] += not hits[0] and hits[2]
        counts["tied"] += times[0] == times[1]
    assert by_view[0] - by_view[2] == counts["lost"] - counts["gained"]
    return dict(n=len(items), by_view=by_view, same_letter=counts["same_letter"],
                lost=counts["lost"], gained=counts["gained"], unresolved=counts["unresolved"],
                ties=counts["tied"], all_four=counts["all_four"])


def miss_list(items, history):
    """Only resolved errors. Show one fixed checkpoint for every error, regardless of its answer."""
    errors = []
    links = {w: read(file_for(w, "links"))["links"] for w in {item["wave"] for item in items}}
    for item in items:
        key, wave, rides = item["key"], item["wave"], item["rides"]
        picked = item["controls"]["clock"]
        loss = item["score"]["loss"]
        if not loss or not loss[picked]:
            continue
        record = item["models"]["Qwen3-0.6B-4bit"]
        result = summarize_run(record, item["score"])
        assert result["after"] == "later" and result["effect"] in {"hurt", "unchanged"}
        trace = record["trace"]
        archived = [history["checks"][wave + "/" + r["id"]]["status"] for r in rides]
        confirmed = archived == ["matched", "matched"]
        snapshot = history["snapshots"][key]
        at, states = snapshot["at"], snapshot["states"]
        assert at == min(r["dep"] for r in rides) - 60
        usable = confirmed and all(f["left"] > at for f in item["facts"]) and all(
            s and not s["unknown"] and s["at"] <= at and s["left"] is None and s["reached"] is None
            and (s["eta"] is None or type(s["eta"]) is int) for s in states)
        later = [s["eta"] for s in states] if usable else None
        errors.append(dict(key=key, rides=rides, left=[r["left"] for r in item["facts"]],
                           reached=[r["reached"] for r in item["facts"]],
                           picked=picked, penalty=loss[picked], at=at, refresh=later, archived=archived,
                           proposed=record["proposed"], effect=result["effect"],
                           forecast=trace, settled=links[wave][trace][0]))
    return errors


def export():
    data = audit()
    items, windows = collect(MORNING)
    assert MODEL in MODELS
    total = contrast(items)
    result = data["stats"]["models"][MODEL]
    assert total["by_view"] == result["views"] and total["all_four"] == result["robust"]
    windows_by_id = {w: contrast([r for r in items if r["wave"] == w]) for w in MORNING}
    for i in range(4):
        assert sum(b["by_view"][i] for b in windows_by_id.values()) == total["by_view"][i]
    example = explain(EXAMPLE, items, windows)
    assert example["checkpoint"] == MODEL and example["forecast"]["trace"] == EXAMPLE
    assert example["pair"] == "m1-023" and example["result"]["before"] == "first"
    assert example["prompts"][0]["answer"] == example["prompts"][2]["answer"]
    assert example["prompts"][0]["train"] != example["prompts"][2]["train"]
    assert example["loss"] == [219, 0]

    def verified(item):
        loss = item["score"]["loss"]
        return loss is not None and loss[item["controls"]["clock"]] == 0

    data["by_arrival_pair"] = {
        "All windows": {**route(items), "Verified": weight((r["rides"], verified(r)) for r in items)},
        "First window": route([r for r in items if r["wave"] == MORNING[0]]),
    }
    assert data["by_arrival_pair"]["All windows"]["Verified"]["correct"] == data["stats"]["policies"]["clock"]["correct"]
    history = read(EVIDENCE / "morning-history.json")
    data["misses"] = miss_list(items, history)
    totals = data["stats"]["policies"]["clock"]
    assert len(data["misses"]) == totals["observed"] - totals["correct"]
    assert sum(r["penalty"] for r in data["misses"]) == totals["seconds"]
    changed = Counter()
    for miss in data["misses"]:
        if miss["refresh"] is not None:
            arrivals = [eta if eta is not None else ride["arr"]
                        for eta, ride in zip(miss["refresh"], miss["rides"])]
            changed["changed_to_win" if int(arrivals[1] < arrivals[0]) != miss["picked"] else "held_loss"] += 1
    for key in ("held_loss", "changed_to_win"):
        assert changed[key] == history["outcomes"].get(key, 0)
    data["swap"] = dict(model=MODEL, views=list(VIEWS), windows=windows_by_id, total=total,
                        example=example)
    return data


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to keep the data checks")
    print(json.dumps(export(), ensure_ascii=False, separators=(",", ":")))
