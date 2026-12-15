"""Exploratory counterfactual, local inference only. No tools execute here.

Change just the example name and its spelling in the example answer. Keep the
question, decoder, model and second example fixed. Publish every condition.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from local_model import EXAMPLES, LocalModel, ROUTE
from policy import ROUTES
from study_cases import trials

NAMES = ("Park", "Port", "Plaza", "Harbor", "Hotel", "Hall", "Maple", "Market", "Meadow",
         "Grove", "West", "Dock")
CONTROLS = ("no fare example", "no examples", "reverse menu")


def demonstration(name):
    if name == "no examples":
        return ()
    if name == "no fare example":
        return EXAMPLES[2:]
    if name == "reverse menu":
        return EXAMPLES
    return (EXAMPLES[0].replace("Park", name), EXAMPLES[1].replace("PARK", name.upper()),
            *EXAMPLES[2:])


def infer(model, question, name):
    messages = [{"role": "assistant" if n % 2 else "user", "content": s}
                for n, s in enumerate((*demonstration(name), question))]
    options = ROUTES[::-1] if name == "reverse menu" else ROUTES
    return model.chat(ROUTE, messages, allowed=options)["text"]


def run(model):
    questions = [t.case for t in trials() if t.split in ("unknown", "absent")]
    out = {}
    for name in (*NAMES, *CONTROLS):
        calls = {t.key: infer(model, t.question, name) for t in questions}
        out[name] = calls
        print(name, Counter(s.split()[1] for s in calls.values()), flush=True)
    if out["Park"] != out["reverse menu"]:
        raise ValueError("Changing the order of the menu changed the greedy result")
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", required=True)
    p.add_argument("--out", type=Path, default=Path("out/examples.json"))
    args = p.parse_args()
    results = run(LocalModel(args.model))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
