"""A single checkpoint can publish its own answers without waiting for the fleet."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from time import time, perf_counter_ns
from uuid import uuid4
import argparse
import json

import sentry_sdk as sdk

from answer_agent import generate, tool
from evening_policy import MODEL, offer, readout, responds, sequence, tag
from rail_agent import load, lookup
from rail_board import cases, epoch, read, utc, write
from rail_policy import QUESTION, display, timetable
from routing_study import Capture
from timetable import Case
from tracing import dump, messages, model_call, scrub, turn


def ask(model, task, table, view):
    system, user, offered = offer(task, table, view)
    stage = tag(task, view)
    if task == "original":
        r = model_call(model, system, [user], stage, allowed=offered, name=MODEL)
        return dict(text=r["text"], usage=[r["input"], r["output"]], finish=r["finish"], margin=None)
    with sdk.start_span(name="chat " + MODEL, attributes={
            "sentry.op": "gen_ai.chat", "gen_ai.operation.name": "chat",
            "gen_ai.agent.name": "Nightline", "gen_ai.provider.name": "mlx",
            "gen_ai.request.model": MODEL, "gen_ai.request.temperature": 0.0,
            "gen_ai.request.max_tokens": 10, "gen_ai.system_instructions": system,
            "gen_ai.input.messages": dump(messages("user", user)),
            "nightline.allowed": dump(offered), "nightline.stage": stage}) as span:
        r = generate(model, "time", system, user, offered)
        if r["margin"] is not None:
            span.set_attribute("nightline.row_margin", r["margin"])
        span.set_attributes({
            "gen_ai.response.model": MODEL, "gen_ai.response.finish_reasons": dump([r["finish"]]),
            "gen_ai.output.messages": dump(messages("assistant", r["text"])),
            "gen_ai.usage.input_tokens": r["usage"][0], "gen_ai.usage.output_tokens": r["usage"][1],
            "gen_ai.usage.total_tokens": sum(r["usage"]),
        })
    return r


def predict(model, key, rides, start, batch, index):
    case = Case(key, key, "08:30", QUESTION)
    before = perf_counter_ns()
    with turn(case, "opposite", batch) as root:
        table = lookup(rides, start)
        replies = {tag(t, v): ask(model, t, table, v) for t, v in sequence(index)}
        picks = tool("MATCH", "time", dict(replies={k: r["text"] for k, r in replies.items()}),
                     lambda: readout(table, replies))
        normal = picks["earlier"][0]
        result = "NO_MATCH" if normal is None else "AB"[normal]
        tokens = sum(sum(r["usage"]) for r in replies.values())
        root.set_attributes({
            "gen_ai.output.messages": dump(messages("assistant", result)),
            "nightline.batch": batch, "nightline.model": MODEL, "nightline.tokens": tokens,
            "nightline.choice": result, "nightline.reversed": sum(responds(picks)),
            "nightline.original": replies["original.board"]["text"],
        })
        trace, root_id = root.trace_id, root.span_id
    return dict(key=key, trace=trace, root=root_id, replies=replies, picks=picks, tokens=tokens,
                ms=round((perf_counter_ns() - before) / 1e6, 3))


def inspect(row, spans, table, batch, index):
    checks = {}
    expected = {tag(t, v): offer(t, table, v) for t, v in sequence(index)}
    for span in spans:
        assert span["status"] == "ok" and span["trace_id"] == row["trace"]
        a = {k: v["value"] for k, v in span["attributes"].items()}
        assert all(k.startswith(("sentry.", "gen_ai.", "nightline.")) for k in a)
        assert a["gen_ai.conversation.id"] == f"nightline-{batch}-opposite-{row['key']}"
        op = a["gen_ai.operation.name"]
        assert a["sentry.op"] == "gen_ai." + op
        if op == "invoke_agent":
            label = "agent"
            assert span["is_segment"] and span["span_id"] == row["root"]
            assert a["nightline.batch"] == batch and a["nightline.case"] == row["key"]
            assert a["nightline.tokens"] == row["tokens"]
            assert a["nightline.reversed"] == sum(responds(row["picks"]))
            pos = row["picks"]["earlier"][0]
            assert a["nightline.choice"] == ("NO_MATCH" if pos is None else "AB"[pos])
        else:
            assert not span["is_segment"] and span["parent_span_id"] == row["root"]
            if op == "chat":
                label = a["nightline.stage"]
                system, user, allowed = expected[label]
                r = row["replies"][label]
                assert a["gen_ai.request.model"] == MODEL and a["gen_ai.system_instructions"] == system
                assert json.loads(a["gen_ai.input.messages"]) == messages("user", user)
                assert json.loads(a["gen_ai.output.messages"]) == messages("assistant", r["text"])
                assert json.loads(a["nightline.allowed"]) == list(allowed)
                assert a.get("nightline.row_margin") == r["margin"]
                assert [a["gen_ai.usage.input_tokens"], a["gen_ai.usage.output_tokens"]] == r["usage"]
                assert a["gen_ai.usage.total_tokens"] == sum(r["usage"])
            else:
                assert op == "execute_tool"
                label = a["gen_ai.tool.name"]
                result = display(table, 0) if label == "BOARD" else row["picks"]
                assert json.loads(a["gen_ai.tool.call.result"]) == result
        assert label not in checks
        checks[label] = [span["span_id"], round(1000 * (span["end_timestamp"] - span["start_timestamp"]), 3)]
    assert set(checks) == {"agent", "BOARD", "MATCH", *expected}
    return checks


def run(path, directory, *, dsn="https://local@example.invalid/1"):
    board = read(path)
    pairs = dict(cases(board))
    start = epoch(board["start"])
    batch, began = uuid4().hex[:10], utc(time())
    sdk.init(dsn=dsn, transport=Capture, traces_sample_rate=1.0, default_integrations=False,
             before_send_span=scrub, before_send=lambda event, hint: None,
             auto_session_tracking=False, send_client_reports=False, server_name="local",
             environment="evening", release="nightline@5.2", max_breadcrumbs=0)
    source = sdk.get_client().transport
    assert isinstance(source, Capture)
    model = load(MODEL, directory)
    records = [predict(model, key, rides, start, batch, i) for i, (key, rides) in enumerate(pairs.items())]
    sdk.flush(timeout=45)
    groups = defaultdict(list)
    for span in source.spans:
        groups[span["trace_id"]].append(span)
    assert len(groups) == len(records) == len(pairs)
    for i, row in enumerate(records):
        table = timetable(pairs[row["key"]], start)
        row["spans"] = inspect(row, groups[row["trace"]], table, batch, i)
    return dict(wave=board["wave"], source=sha256(path.read_bytes()).hexdigest(), model=MODEL,
                began=began, finished=utc(time()), batch=batch, runs=records), source


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("board", type=Path)
    p.add_argument("--weights", type=Path, default=Path("out/fleet") / MODEL)
    p.add_argument("--out", type=Path, default=Path("out/rail/evening.json"))
    args = p.parse_args()
    if not __debug__:
        p.error("Enable the checks by running without -O")
    data, _ = run(args.board, args.weights)
    write(args.out, data)
    print(len(data["runs"]), "offline traces")
