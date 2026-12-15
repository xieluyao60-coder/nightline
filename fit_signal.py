"""Fit nine small linear heads from old questions and the extra development phrases."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from fleet import FLEET, load, predict
from readout import indices, Observe, project, WEIGHTS
from signal_dev import training


def fit(rows, labels):
    """Center each response, scale columns, then regress signed intent with ridge."""
    x = np.asarray(rows, dtype=np.float64)
    x -= x.mean(axis=1, keepdims=True)
    y = np.array([1. if label == "NEXT" else -1. for label in labels])
    mean = x.mean(axis=0)
    scale = np.maximum(x.std(axis=0), .2)
    z = (x - mean) / scale
    w = np.linalg.solve(z.T @ z + .4 * len(x) * np.eye(x.shape[1]), z.T @ (y - y.mean()))
    return {"bias": round(float(y.mean() - mean @ (w / scale)), 12),
            "coefficients": [round(float(a), 12) for a in w / scale]}


def observe(name, directory, work):
    examples = list(training())
    model = load(name, directory)
    columns = indices(model.tok)
    adapter = Observe(model, columns)
    rows = []
    for question, station, label in examples:
        routes = ("NEXT " + station, "FARE " + station)
        result = predict(adapter, name, question, routes)
        rows.append(dict(raw=result["text"].split()[0], values=adapter.values))
    if work:
        work.mkdir(exist_ok=True, parents=True)
        (work / (name + ".json")).write_text(json.dumps(rows))
    vectors = [r["values"] for r in rows]
    targets = [label for _, _, label in examples]
    raw = sum(r["raw"] == y for r, y in zip(rows, targets))
    # Each template appears once. Report five-fold development predictions for diagnosis.
    held = 0
    folds = [int(hashlib.sha256(q.encode()).hexdigest(), 16) % 5 for q, _, _ in examples]
    for fold in range(5):
        head = fit([v for v, f in zip(vectors, folds) if f != fold],
                   [y for y, f in zip(targets, folds) if f != fold])
        held += sum((project(v, head) > 0) == (y == "NEXT")
                    for v, y, f in zip(vectors, targets, folds) if f == fold)
    print(name, "columns", len(columns), "templates", len(rows), "raw", raw,
          "out of fold", held, flush=True)
    return dict(columns=columns, **fit(vectors, targets))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--weights", type=Path, default=Path("out/fleet"))
    source.add_argument("--paths", type=Path, help="Local JSON mapping model names to directories")
    parser.add_argument("--out", type=Path, default=WEIGHTS)
    parser.add_argument("--observations", type=Path, help="Save development vectors locally")
    args = parser.parse_args()
    directories = (json.loads(args.paths.read_text()) if args.paths else
                   {name: args.weights / name for name in FLEET})
    heads = {name: observe(name, Path(directories[name]), args.observations) for name in FLEET}
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_text(json.dumps(heads, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
