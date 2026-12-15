"""Run all three policies on each identical question. Keep all visitor inputs local."""
import argparse
import json
from pathlib import Path
from uuid import uuid4

import sentry_sdk as sdk

from fleet import FLEET, load
from pair_run import execute as scope
from readout import weights
from retest_bank import cases, rotate
from scope_gate import pocket
from service_context import check
from signal_bank import cases as first
from signal_run import Capture, execute, pack
from tracing import configure, dump, validate

ARMS = ("scope", "signal", "signal_v2")


def run(directories, send=False, *, development=False, rotation=0):
    if send and (development or rotation):
        raise ValueError("Only the locked, unmodified retest is eligible for delivery")
    if development:
        questions = first()
    else:
        questions = cases()
    if rotation:
        questions = list(rotate(questions, rotation))
    batch = uuid4().hex[:10]
    weights()
    pocket()
    configure(send, transport=Capture, retest=True)
    capture = sdk.get_client().transport
    rows = []
    for k, (name, directory) in enumerate(directories.items()):
        print("Measuring", name, flush=True)
        model = load(name, directory)
        for i, trial in enumerate(questions):
            for j in range(3):
                arm = ARMS[(i + j + k) % 3]
                if arm == "scope":
                    row = scope(model, name, trial, arm, batch)
                elif arm == "signal":
                    row = execute(model, name, trial, batch)
                else:
                    row = execute(model, name, trial, batch, variant=arm, contract=check)
                rows.append(row)
        del model
    sdk.flush(timeout=30)
    print("SDK spans", validate(capture.spans, rows), flush=True)
    data, vectors = pack(rows, capture.spans, questions, directories, batch, arms=ARMS)
    return data, vectors, capture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--weights", type=Path, default=Path("out/fleet"))
    source.add_argument("--paths", type=Path)
    parser.add_argument("--development", action="store_true", help="Use the first 72 pairs")
    parser.add_argument("--rotation", choices=(0, 1, 2), type=int, default=0)
    parser.add_argument("--model", action="append", choices=FLEET)
    parser.add_argument("--out", type=Path, default=Path("out/retest"))
    args = parser.parse_args()
    paths = json.loads(args.paths.read_text()) if args.paths else {}
    dirs = {n: Path(paths.get(n, args.weights / n)) for n in args.model or FLEET}
    data, features, _ = run(dirs, development=args.development, rotation=args.rotation)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "retest.json").write_text(dump(data) + "\n")
    (args.out / "retest_vectors.json").write_text(dump(features) + "\n")
    print("Local replay", data["batch"], args.out)


if __name__ == "__main__":
    main()
