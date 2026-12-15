"""Build a compact, searchable index and byte-identical local copies of the sealed records."""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil

from answer_policy import ARMS, WINDOWS, scores as answer_scores
from audit_answers import evaluate
from audit_kiosk import score as kiosk_score
import audit_evening
import audit_context
import audit_delivery
import audit_twins
from audit_rail import MODELS, PLAN, PRIMARY, SUFFIXES, WAVES, collect, file_for, rollup
from rail_board import CREDIT, EVIDENCE, NAMES, read
from rail_score import summarize_run

DIRECTORY = Path(__file__).parent / "docs" / "rail"
SHORT = ["Qwen3 0.6B", "SmolLM2 135M", "SmolLM2 360M", "Lille 130M", "Qwen2.5 0.5B",
         "Qwen3.5 0.8B", "Granite 4 H 1B", "Danube2 1.8B", "Qwen3 1.7B", "Qwen3 4B", "Qwen3 8B"]


def featured(items, alternatives=None):
    """Choose illustrations by measured effect. Never filter the denominator."""
    settled = [item for item in items if item["score"]["loss"] is not None]
    if not settled:
        return {"example": items[0]["key"]}

    def difference(item):
        loss = item["score"]["loss"]
        return loss[0] - loss[item["controls"]["clock"]]

    def arrived_second(item):
        a, b = item["facts"]
        return a["left"] < b["left"] and item["score"]["loss"][0] > 0

    def wins(item):
        a, b = item["rides"]
        return (difference(item) > 0 and arrived_second(item) and a["dep"] < b["dep"]
                and item["models"][PRIMARY]["pattern"] == "row"
                and item["models"][PRIMARY]["proposed"] == 0)

    options = [row for row in settled if wins(row)] or settled
    alternatives = alternatives or {}

    def passed(item):
        row = alternatives[item["key"]]["time"]
        return answer_scores(row["picks"], item["score"]["loss"])["all_four"]

    tested = [row for row in options if row["key"] in alternatives and passed(row)]
    # The longest reversal in the first window is the worked example in the article.
    first = [row for row in options if row["key"] == "w1-040"]
    result = {"example": max(first or tested or options, key=difference)["key"]}
    if tested:
        result["answer"] = max(tested, key=difference)["key"]
    elif alternatives:
        result["answer"] = next(iter(alternatives))
    fails = [row for row in settled if row["key"] in alternatives and not passed(row)]
    if fails:
        # Prefer a real model error rather than a data gap.
        def error(item):
            attempt = alternatives[item["key"]]["time"]["picks"]
            old = item["controls"]["clock"]
            loss = item["score"]["loss"]
            return (int(loss[old] == 0 and any(i is not None and loss[i] for i in attempt)), max(loss))
        result["miss"] = max(fails, key=error)["key"]
    # Wrong direction after a check, mistaken forecast, then a real airport example.
    hurts = [item for item in settled if difference(item) < 0]
    if hurts:
        result["hurt"] = min(hurts, key=difference)["key"]
    losses = [item for item in settled if item["score"]["loss"][item["controls"]["clock"]] > 0]
    if losses:
        result["wrong"] = max(losses, key=lambda z: max(z["score"]["loss"]))["key"]
    airport = [row for row in settled if row["rides"][0]["stop"] == "LEN"]
    if airport:
        result["airport"] = min(airport, key=lambda z: max(z["score"]["loss"]))["key"]
    estimates = [item for item in settled if item["controls"]["schedule"] != item["controls"]["clock"]]
    if estimates:
        result["estimate"] = max(estimates, key=lambda z: max(z["score"]["loss"]))["key"]
    return result


def index_row(item):
    x, y = item["rides"]
    runs, score = item["models"], item["score"]
    # One character per model, for local filtering without loading the six full ledgers.
    patterns = "".join(runs[name]["pattern"][0] for name in MODELS)
    effects = "".join(dict(helped="+", hurt="-", unchanged="=", tie="t", unresolved="?")
                      [summarize_run(runs[name], score)["effect"]] for name in MODELS)
    return dict(k=item["key"], route=x["origin"] + "-" + x["stop"], t=x["dep"],
                codes=[r["line"] + " " + str(r["number"]) for r in (x, y)],
                p=patterns, e=effects, cost=score["loss"], pick=item["controls"]["clock"],
                scheduled=item["controls"]["schedule"])


def compact(path, obj):
    path.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")


def evening(out, commits):
    """Keep the diagnostic separate from the original six windows and their totals."""
    samples, records, index = [], {}, []
    for w in audit_evening.EVENING:
        rows, info = audit_evening.check_wave(w, commits)
        samples.extend(rows)
        records[w] = info
        info["proof"]["wave"] = w
        info["hashes"] = {}
        for part in ("board", "picks", "results"):
            src = file_for(w, part)
            info["hashes"][part] = audit_evening.digest(src)
            shutil.copyfile(src, out / src.name)
        for rides, row, result in rows:
            p = row["picks"]
            losses = result["loss"]
            x = answer_scores(p["earlier"], losses)["all_four"]
            y = answer_scores(p["later"], audit_evening.reverse(losses))["all_four"]
            c = answer_scores(p["contrast"], losses)["all_four"]
            index.append(dict(k=row["key"], trace=row["trace"], both=x and y,
                              same=any(a is not None and a == b for a, b in zip(p["earlier"], p["later"])),
                              gained=c and not x, lost=x and not c))
    return dict(stats=audit_evening.summary(samples), seals=records, rows=index)


def export(out, waves, commits):
    pairs, seals = collect(waves, commits=commits)
    summary = rollup(pairs)
    out.mkdir(parents=True, exist_ok=True)
    lookups, alternatives, study = {}, {}, None
    selected = {w: seals[w] for w in seals if w in WINDOWS}
    kiosk = None
    if selected:
        kiosk = kiosk_score(selected, commits=commits)
        study, alternatives = evaluate([p for p in pairs if p["wave"] in selected], selected, commits)
        study["plan"] = "ee415110f50d0ffe5778c38ffef1c9002de64b96"
    for w in seals:
        if w in selected:
            receipt = kiosk["batches"][w]
            receipt["proof"]["wave"] = w
            kiosk_file = file_for(w, "kiosk")
            shutil.copyfile(kiosk_file, out / kiosk_file.name)
            src = file_for(w, "answers")
            shutil.copyfile(src, out / src.name)
            seals[w]["hashes"]["answers"] = study["seals"][w]["sha256"]
            for record in read(src)["runs"]:
                assert record["trace"] not in lookups
                lookups[record["trace"]] = [record["key"], 0, record["arm"]]
        for suffix in SUFFIXES:
            src = file_for(w, suffix)
            shutil.copyfile(src, out / src.name)
        links = read(file_for(w, "links"))["links"]
        for row in read(file_for(w, "picks"))["runs"]:
            pair = [row["key"], MODELS.index(row["model"])]
            for trace in (row["trace"], links[row["trace"]][0]):
                if trace in lookups:
                    raise ValueError("Duplicate trace ID")
                lookups[trace] = pair
    assert len(lookups) == 2 * len(MODELS) * len(pairs) + len(ARMS) * len(alternatives)
    aliases = dict(zip(MODELS, SHORT))
    assert len(aliases) == len(SHORT) == len(MODELS)
    counts = Counter(k for row in pairs for k in [row["wave"]])
    assert all(n == seals[w]["count"] for w, n in counts.items())
    context = None
    if "w1" in seals:
        other = read(EVIDENCE / "controls.json")["runs"]
        context = dict(stats=audit_context.compare(commits),
                       labels={model: {key: {arm: item["labels"] for arm, item in row.items()}
                                       for key, row in records.items()} for model, records in other.items()})
    followup = evening(out, commits) if tuple(waves) == tuple(WAVES) else None
    recovery, twins, explore, history = None, None, None, None
    if followup is not None:
        twins = audit_twins.compare(commits)
        past = read(EVIDENCE / "history.json")
        history = dict(timeline=past["timeline"], summary=past["summary"])
        receipt = EVIDENCE / "explore.json"
        explore = audit_delivery.compare(receipt)["explore"]
        recovery = read(receipt)["recovery"]
        assert recovery["trace"] in lookups
    windows = {w: rollup([row for row in pairs if row["wave"] == w]) for w in seals}
    assert sum(r["n"] for r in windows.values()) == summary["n"]
    for policy, total in summary["policies"].items():
        assert sum(r["policies"][policy]["correct"] for r in windows.values()) == total["correct"]
    compact(out / "overview.json", dict(credit=CREDIT, plan=PLAN, names=NAMES, models=MODELS,
                                       titles=aliases, seals=seals, stats=summary, study=study, kiosk=kiosk,
                                       windows=windows, evening=followup, recovery=recovery, twins=twins, explore=explore,
                                       history=history, context=context, featured=featured(pairs, alternatives),
                                       rows=[index_row(item) for item in pairs]))
    compact(out / "traces.json", lookups)
    compact(out / "speech.json", read(EVIDENCE.parent / "voice" / "holdout.json"))
    print("Exported", len(pairs), "boards and", len(lookups), "trace IDs")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=DIRECTORY)
    p.add_argument("--wave", action="append", choices=WAVES)
    p.add_argument("--commits", action="store_true")
    args = p.parse_args()
    if args.wave and args.out.resolve() == DIRECTORY.resolve():
        p.error("Use a scratch directory for a partial export")
    if not __debug__:
        p.error("Run without -O to enable all checks")
    export(args.out, args.wave or WAVES, args.commits)
