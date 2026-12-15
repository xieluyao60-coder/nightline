"""Run Nightline on the locked projections before the trains leave. Offline by default."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns, time
from uuid import uuid4

import sentry_sdk as sdk

from fleet import FLEET as PREVIOUS, verify_directory
from local_model import LocalModel
from rail_board import EVIDENCE, cases, epoch, read, utc, write
from rail_policy import (QUESTION, VIEWS, decide, display, instruction, prompt_digest,
                         rules, timetable)
from routing_study import Capture
from timetable import Case
from tracing import configure, dump, messages, model_call, turn


FLEET = {**PREVIOUS, **read(EVIDENCE / "extra.json")}


def load(name, directory):
    verify_directory(name, directory, manifest=FLEET)
    model = LocalModel(directory)
    model.chat(None, messages("user", "Reply A or B."), allowed=("A", "B"))
    return model


def lookup(rides, start):
    with sdk.start_span(name="execute_tool BOARD", attributes={
        "sentry.op": "gen_ai.execute_tool", "gen_ai.operation.name": "execute_tool",
        "gen_ai.agent.name": "Nightline", "gen_ai.tool.name": "BOARD",
        "gen_ai.tool.call.arguments": dump(dict(origin="Pier", destination="Hill", options=2)),
    }) as span:
        table = timetable(rides, start)
        span.set_attribute("gen_ai.tool.call.result", dump(display(table, 0)))
    return table


def verify(table, labels):
    with sdk.start_span(name="execute_tool VERIFY", attributes={
        "sentry.op": "gen_ai.execute_tool", "gen_ai.operation.name": "execute_tool",
        "gen_ai.agent.name": "Nightline", "gen_ai.tool.name": "VERIFY",
        "gen_ai.tool.call.arguments": dump(dict(replies=labels, arrivals=[r["arrive"] for r in table])),
    }) as span:
        decision = decide(table, labels)
        span.set_attribute("gen_ai.tool.call.result", dump(decision))
    return decision


def predict(model, name, key, rides, start, batch, rotation):
    """One instrumented request with four independent views including the normal ordering."""
    case = Case(key, key + "-" + name, "08:30", QUESTION)
    before = perf_counter_ns()
    with turn(case, "two_trains", batch) as root:
        table = lookup(rides, start)
        answers = [None] * 4
        for i in range(4):
            v = (rotation + i) % 4
            system, dialog = instruction(FLEET[name]["fold"], table, v)
            answers[v] = model_call(model, system, dialog, VIEWS[v], allowed=("A", "B"), name=name)
        labels = "".join(reply["text"] for reply in answers)
        d = verify(table, labels)
        tokens = sum(r["input"] + r["output"] for r in answers)
        root.set_attributes({
            "gen_ai.output.messages": dump(messages("assistant", "AB"[d["choice"]])),
            "nightline.batch": batch, "nightline.model": name, "nightline.replies": labels,
            "nightline.tokens": tokens, "nightline.pattern": d["pattern"],
            "nightline.proposal": labels[0], "nightline.choice": "AB"[d["choice"]],
            "nightline.revised": d["revised"], "nightline.stable_only": "AB"[d["stable_only"]],
            "nightline.rotation": rotation,
        })
        trace, root_id = root.trace_id, root.span_id
    elapsed = round((perf_counter_ns() - before) / 1e6, 3)
    return dict(key=key, model=name, labels=labels, **d, trace=trace, root=root_id,
                rotation=rotation, ms=elapsed, tokens=tokens,
                usage=[[r["input"], r["output"]] for r in answers])


def check(row, spans, rides, start, batch):
    """Read back the SDK wire fields, including every presentation and parent edge."""
    table = timetable(rides, start)
    assert len(spans) == 7
    assert row["choice"] == rules(rides)["clock"]
    seen, usage = {}, 0
    for span in spans:
        assert span["status"] == "ok" and span["trace_id"] == row["trace"]
        a = {k: v["value"] for k, v in span["attributes"].items()}
        assert all(k.startswith(("sentry.", "gen_ai.", "nightline.")) for k in a)
        assert a["gen_ai.conversation.id"] == f"nightline-{batch}-two_trains-{row['key']}-{row['model']}"
        operation = a["gen_ai.operation.name"]
        assert a["sentry.op"] == "gen_ai." + operation
        if operation == "invoke_agent":
            assert span["is_segment"] and span["span_id"] == row["root"]
            for k, val in dict(batch=batch, pattern=row["pattern"], replies=row["labels"],
                               choice="AB"[row["choice"]], model=row["model"], case=row["key"],
                               revised=row["revised"], tokens=row["tokens"]).items():
                assert a["nightline." + k] == val
            tag = "agent"
        else:
            assert not span["is_segment"] and span["parent_span_id"] == row["root"]
            if operation == "chat":
                tag = a["nightline.stage"]
                v = VIEWS.index(tag)
                name = row["model"]
                system, text = instruction(FLEET[name]["fold"], table, v)
                assert a.get("gen_ai.system_instructions") == system
                assert json.loads(a["gen_ai.input.messages"]) == messages("user", text[0])
                assert json.loads(a["gen_ai.output.messages"]) == messages("assistant", row["labels"][v])
                assert a["gen_ai.request.model"] == name
                assert [a[f"gen_ai.usage.{k}_tokens"] for k in ("input", "output")] == row["usage"][v]
                usage += a["gen_ai.usage.total_tokens"]
            else:
                assert operation == "execute_tool"
                tag = a["gen_ai.tool.name"]
                target = display(table, 0) if tag == "BOARD" else decide(table, row["labels"])
                assert json.loads(a["gen_ai.tool.call.result"]) == target
        assert tag not in seen
        seen[tag] = [span["span_id"], round(1000 * (span["end_timestamp"] - span["start_timestamp"]), 3)]
    assert set(seen) == {"agent", "BOARD", "VERIFY", *VIEWS} and usage == row["tokens"]
    return seen


def run(path, dirs, *, capture=False):
    """Even with capture=True the transport is an in-memory outbox. No HTTP delivery here."""
    board = read(path)
    pairs = dict(cases(board))
    start = epoch(board["start"])
    batch, began = uuid4().hex[:10], utc(time())
    configure(capture, transport=Capture, rail=True)
    source = sdk.get_client().transport
    if capture and not isinstance(source, Capture):
        raise RuntimeError("A local outbox is required")
    rows = []
    for m, (name, directory) in enumerate(dirs.items()):
        clock = time()
        model = load(name, directory)
        for i, (key, rides) in enumerate(pairs.items()):
            rows.append(predict(model, name, key, rides, start, batch, (m + i) % 4))
        del model
        print(name, len(pairs), "pairs", round(time() - clock, 2), "s with load", flush=True)
    sdk.flush(timeout=45)
    seen = defaultdict(list)
    for span in source.spans:
        seen[span["trace_id"]].append(span)
    assert len(seen) == len(rows) == len(pairs) * len(dirs)
    for row in rows:
        row["spans"] = check(row, seen[row["trace"]], pairs[row["key"]], start, batch)
    controls = {key: dict(**rules(rides), prompt=prompt_digest(timetable(rides, start)))
                for key, rides in pairs.items()}
    return dict(wave=board["wave"], batch=batch, began=began, finished=utc(time()),
                source=sha256(path.read_bytes()).hexdigest(), controls=controls, runs=rows), source


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("board", type=Path, nargs="?")
    p.add_argument("--downloads", action="store_true", help="Print the pinned fetch commands")
    p.add_argument("--paths", type=Path)
    p.add_argument("--weights", type=Path, default=Path("out/fleet"))
    p.add_argument("--model", action="append", choices=FLEET)
    p.add_argument("--out", type=Path, default=Path("out/rail/replay.json"))
    args = p.parse_args()
    if args.downloads:
        import shlex
        for name in args.model or FLEET:
            entry = FLEET[name]
            print(shlex.join(["hf", "download", "mlx-community/" + name, *entry["sha256"],
                              "--revision", entry["revision"], "--local-dir", str(args.weights / name)]))
        return
    if not args.board:
        p.error("Provide a board or use --downloads")
    locations = read(args.paths) if args.paths else {}
    dirs = {n: Path(locations.get(n, args.weights / n)) for n in args.model or FLEET}
    results, memory = run(args.board, dirs)
    write(args.out, results)
    print(len(results["runs"]), "offline traces,", len(memory.spans), "spans", args.out)


if __name__ == "__main__":
    main()
