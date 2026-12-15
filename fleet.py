"""Load only the exact local MLX checkpoints used in the comparison."""
import hashlib
import json
from pathlib import Path

from local_model import EXAMPLES, LocalModel, ROUTE

MANIFEST = Path(__file__).parent / "evidence" / "checkpoints.json"
FLEET = json.loads(MANIFEST.read_text())


def verify_directory(name, directory, *, manifest=FLEET):
    files = manifest[name]["sha256"]
    if not directory.is_dir():
        raise ValueError(f"Missing local directory for {name}")
    extras = {p.name for p in directory.iterdir() if not p.name.startswith(".")} - files.keys()
    if extras:
        raise ValueError(f"Unexpected files in {name}: {sorted(extras)}")
    for filename, sha in files.items():
        h = hashlib.sha256()
        with (directory / filename).open("rb") as src:
            for block in iter(lambda: src.read(1024 * 1024), b""):
                h.update(block)
        if h.hexdigest() != sha:
            raise ValueError(f"Hash mismatch for {name}/{filename}")


def prompt(name, question):
    messages = [*EXAMPLES, question]
    if FLEET[name]["fold"]:
        messages[0] = ROUTE + "\n\n" + messages[0]
        return None, messages
    return ROUTE, messages


def predict(model, name, question, routes):
    if not routes:
        return None
    system, texts = prompt(name, question)
    messages = [{"role": "assistant" if i % 2 else "user", "content": s}
                for i, s in enumerate(texts)]
    return model.chat(system, messages, allowed=routes)


def load(name, directory):
    verify_directory(name, directory)
    model = LocalModel(directory)
    predict(model, name, "Next train from Pier?", ("NEXT PIER", "FARE PIER"))
    return model


if __name__ == "__main__":
    import argparse
    import shlex
    parser = argparse.ArgumentParser(description="Print data-only download commands for review")
    parser.add_argument("names", nargs="*", help="Only list the requested checkpoints")
    args = parser.parse_args()
    for model in args.names or FLEET:
        entry = FLEET[model]
        print(shlex.join(["hf", "download", "mlx-community/" + model, *entry["sha256"],
                          "--revision", entry["revision"], "--local-dir", "out/fleet/" + model]))
