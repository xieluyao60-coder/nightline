"""An offline replay of the first station token. No tool calls or telemetry.

Hold the verb from each recorded Menu output fixed. Compare the best legal first
piece with the highest-probability complete station including end of sequence.
The model must pick a station in both comparisons. Neither makes a valid choice
possible when the question omits a supported station.
"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path

from examples import demonstration
from local_model import LocalModel, ROUTE, menu_sampler
from policy import STATIONS

ROOT = Path(__file__).resolve().parent
STORED = ROOT / "evidence" / "decoding.json"
PROMPTS = ("Park", "Harbor", "no examples")


def token_scores(model, question, example, route):
    from mlx_lm.generate import generate_step
    import mlx.core as mx
    tok = model.tok
    dialog = [*demonstration(example), question]
    messages = [{"role": "assistant" if n % 2 else "user", "content": s}
                for n, s in enumerate(dialog)]
    ids = tok.apply_chat_template(
        [{"role": "system", "content": ROUTE}, *messages],
        tokenize=True, add_generation_prompt=True, enable_thinking=False, return_dict=False)

    def encode(s):
        return tok.encode(s, add_special_tokens=False)

    verb, predicted = route.split()
    prefix = encode(verb)
    first, full, legal = {}, {}, []
    best = None
    for name in STATIONS:
        action = f"{verb} {name}"
        tokens = encode(action) + [tok.eos_token_id]
        if tokens[:len(prefix)] != prefix:
            raise ValueError("This tokenizer does not separate the verb")
        # Force one legal continuation but read the full, unmasked model log probabilities.
        stream = generate_step(mx.array(ids), model.model, max_tokens=len(tokens),
                               sampler=menu_sampler(tok, (action,)))
        steps = list(stream)
        if [i for i, _ in steps] != tokens:
            raise ValueError("Teacher forcing failed")
        station = steps[len(prefix):]
        initial, distribution = station[0]
        legal.append(initial)
        if best is None:
            best = int(mx.argmax(distribution).item())
        first[name] = float(distribution[initial].item())
        full[name] = sum(float(scores[i].item()) for i, scores in station)
    if len(set(legal)) != len(STATIONS):
        raise ValueError("This tokenizer needs a deeper branching point")
    if max(first, key=first.get) != predicted:
        raise ValueError("First piece does not reproduce the recorded decision")
    return dict(verb=verb, original=predicted, top_id=best, top_piece=tok.decode([best]),
                forced=best not in legal, first_logp=first, full_logp=full,
                full_choice=max(full, key=full.get))


def run(directory, data, decisions):
    model = LocalModel(directory)
    out = {}
    for name in PROMPTS:
        records = {}
        for r in data:
            key = r["key"]
            if name == "Park":
                route = r["turns"]["menu"]["action"]
            elif key in decisions[name]:
                route = decisions[name][key]
            else:
                continue
            records[key] = token_scores(model, r["question"], name, route)
        out[name] = records
    return out


def verify_scores(out, data, decisions):
    if set(out) != set(PROMPTS):
        raise ValueError("Missing prompt condition")
    for name, rows in out.items():
        expected = ({r["key"]: r["turns"]["menu"]["action"] for r in data}
                    if name == "Park" else decisions[name])
        if set(rows) != set(expected):
            raise ValueError("Question bank changed")
        for key, r in rows.items():
            first, full = r["first_logp"], r["full_logp"]
            if set(first) != set(STATIONS) or set(full) != set(STATIONS):
                raise ValueError("Missing station")
            if any(not math.isfinite(full[s]) or not full[s] <= first[s] <= 0 for s in STATIONS):
                raise ValueError("Invalid log probability")
            if (max(first, key=first.get) != r["original"] or
                    max(full, key=full.get) != r["full_choice"] or
                    f'{r["verb"]} {r["original"]}' != expected[key] or
                    r["forced"] != (r["top_id"] not in (472, 82485, 393))):
                raise ValueError(f"Replay changed for {name} / {key}")


def report(out, data, decisions):
    for name in PROMPTS:
        sample = [out[name][key] for key in decisions[name]]
        print(name, "unknown / absent only", Counter(r["original"] for r in sample),
              Counter(r["full_choice"] for r in sample), flush=True)
    print("If the kiosk withheld calls when the station mask displaced the top token")
    for split in ("pilot", "fresh", "unknown", "absent", "either", "limit"):
        counts = Counter()
        for r in data:
            if r["split"] == split:
                rec = out["Park"][r["key"]]
                counts["ask" if rec["forced"] else r["turns"]["menu"]["outcome"]] += 1
        print(split, dict(counts))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", help="Recompute the probe with local weights (optional)")
    p.add_argument("--case", help="Inspect one of the 216 original questions")
    p.add_argument("--out", type=Path, default=Path("out/pieces.json"))
    args = p.parse_args()
    bank = json.loads((ROOT / "docs/receipts.json").read_text())["records"]
    variants = json.loads((ROOT / "docs/examples.json").read_text())
    results = run(args.model, bank, variants) if args.model else json.loads(STORED.read_text())
    verify_scores(results, bank, variants)
    if args.model:
        args.out.parent.mkdir(exist_ok=True, parents=True)
        args.out.write_text(json.dumps(results, ensure_ascii=True, allow_nan=False,
                                       separators=(",", ":")) + "\n")
    if args.case:
        if args.case not in results["Park"]:
            p.error("Choose a question from the published receipts")
        case = next(r for r in bank if r["key"] == args.case)
        print(case["question"], "Menu trace", case["turns"]["menu"]["trace"])
        print(json.dumps(results["Park"][args.case], indent=2))
    else:
        report(results, bank, variants)
