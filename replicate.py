"""Run the same 216 routing questions on additional pinned models, offline only."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from local_model import LocalModel, EXAMPLES, ROUTE
from policy import POLICIES, ROUTES, offer
from study_cases import trials
from verify import replay, score

ROOT = Path(__file__).resolve().parent
QWEN = "Qwen3-0.6B-4bit"
MODELS = {
    QWEN: ("73e3e38d981303bc594367cd910ea6eb48349da8",
           "392e8d466d56100ada00eb82031fb854297fc9e389b7d303eba3af114e87bce2"),
    "SmolLM2-135M-Instruct-8bit": ("0f0d9b8218915bc34d401e1a340b8c049d300d5e",
                                  "ec569c771e56424636be99625aba9031abc525a68a5f4ab16d678eca96fef12c"),
    "SmolLM2-360M-Instruct-6bit": ("642affd1f9e387d1b56c745894afc83795aebe1d",
                                  "e1d91f0b07639d97eda9ca1a2028c2030391e4c8dd50f2293db8884879ad5058"),
}


def identify(directory):
    digest = sha256()
    with (directory / "model.safetensors").open("rb") as src:
        for chunk in iter(lambda: src.read(1 << 20), b""):
            digest.update(chunk)
    for name, (_, expected) in MODELS.items():
        if digest.hexdigest() == expected:
            return name
    raise ValueError("Use one of the pinned model revisions")


def infer(model, question, policy):
    choices = offer(question, policy).routes
    if choices == ():
        return None
    messages = [{"role": "assistant" if i % 2 else "user", "content": text}
                for i, text in enumerate((*EXAMPLES, question))]
    return model.chat(ROUTE, messages, allowed=choices)["text"]


def record(directory):
    name = identify(directory)
    model = LocalModel(directory)
    rows = {}
    for i, trial in enumerate(trials()):
        decisions = {}
        for j in range(len(POLICIES)):
            policy = POLICIES[(i+j) % len(POLICIES)]
            decisions[policy] = infer(model, trial.case.question, policy)
        rows[trial.case.key] = decisions
    return {"model": name, "revision": MODELS[name][0], "replies": rows}


def original():
    data = json.loads((ROOT / "docs/receipts.json").read_text())
    replies = {q["key"]: {p: q["turns"][p]["reply"] for p in POLICIES} for q in data["records"]}
    return {"model": QWEN, "revision": MODELS[QWEN][0], "replies": replies}


def evaluate(data):
    if data["revision"] != MODELS[data["model"]][0]:
        raise ValueError("Model revision mismatch")
    book = {q.case.key: q for q in trials()}
    if data["replies"].keys() != book.keys():
        raise ValueError("Incomplete recording")
    report = {p: {k: Counter() for k in ("pilot", "fresh", "stops", "limits")} for p in POLICIES}
    destinations = Counter()
    for key, trial in book.items():
        group = trial.split if trial.route else "limits" if trial.split == "limit" else "stops"
        choices = data["replies"][key]
        if set(choices) != set(POLICIES):
            raise ValueError("Incomplete policy comparison")
        for policy, reply in choices.items():
            allowed = offer(trial.case.question, policy).routes
            if (allowed == ()) != (reply is None) or (allowed and reply not in allowed):
                raise ValueError(f"Invalid reply at {key} / {policy}")
            action = reply if reply in ROUTES else None
            code = replay(action, trial.case.when)
            result = score(trial.route, trial.case.expected, action, code)
            report[policy][group][result] += 1
            if trial.split in ("unknown", "absent") and policy == "menu":
                destinations[action.split()[1]] += 1
    return report, destinations


def show(data):
    report, stops = evaluate(data)
    print(data["model"], "Menu on missing or unsupported stops", dict(stops))
    for policy, counts in report.items():
        print(policy, "pilot", counts["pilot"]["correct"], "fresh", dict(counts["fresh"]),
              "false calls", counts["stops"]["false_call"], counts["limits"]["false_call"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, help="Directory of pinned MLX weights")
    parser.add_argument("--out", type=Path, default=Path("out"))
    args = parser.parse_args()
    if args.model:
        recorded = record(args.model)
        show(recorded)
        if recorded["model"] == QWEN and recorded != original():
            raise ValueError("Qwen replies differ from the Sentry recording")
        args.out.mkdir(exist_ok=True, parents=True)
        path = args.out / (recorded["model"] + ".json")
        path.write_text(json.dumps(recorded, ensure_ascii=True, sort_keys=True, indent=2) + "\n")
    else:
        show(original())
        for name in MODELS:
            if name != QWEN:
                data = json.loads((ROOT / "evidence" / (name + ".json")).read_text())
                if data["model"] != name:
                    raise ValueError("Unexpected model in recording")
                show(data)
