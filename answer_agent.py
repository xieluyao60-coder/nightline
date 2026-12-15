"""Replicate the independent answer-format test. The SDK is always captured locally."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns, time
from uuid import uuid4
import argparse
import json

import sentry_sdk as sdk

from answer_policy import ARMS, LIMIT, MODEL, prompt, resolve
from local_model import menu_sampler
from rail_agent import load
from rail_board import EVIDENCE, cases, epoch, read, utc, write
from rail_policy import QUESTION, VIEWS, timetable
from routing_study import Capture
from timetable import Case
from tracing import dump, messages, scrub, turn


def branch(tok, offered):
    """Locate the first and only true menu decision. Shared prefix tokens are forced."""
    tokens = [tok.encode(x, add_special_tokens=False) for x in offered]
    assert len(tokens) == 2 and len(tokens[0]) == len(tokens[1])
    for i, (x, y) in enumerate(zip(*tokens)):
        if x != y:
            return i, [x, y]
    return -1, []


def generate(model, arm, system, user, offered):
    from mlx_lm import stream_generate
    from mlx_lm.sample_utils import make_sampler
    dialog = [*messages("system", system), *messages("user", user)]
    ids = model.tok.apply_chat_template(dialog, tokenize=True, add_generation_prompt=True,
                                        enable_thinking=False, return_dict=False)
    if arm == "free":
        sampler = make_sampler(temp=0)
        index, pair = -1, []
    else:
        sampler = menu_sampler(model.tok, offered)
        index, pair = branch(model.tok, offered)
    margin = None
    chunks = []
    for i, event in enumerate(stream_generate(model.model, model.tok, ids, sampler=sampler,
                                               max_tokens=LIMIT[arm])):
        if i == index:
            # Signed preference for the top row over the bottom, before the mask.
            top, bottom = event.logprobs[pair].tolist()
            margin = float(top - bottom)
        chunks.append(event.text)
    text = "".join(chunks).strip()
    if arm != "free":
        assert text in offered and (margin is None) == (offered[0] == offered[1])
        if margin:
            assert text == offered[int(margin < 0)]
    return dict(text=text, finish=event.finish_reason, margin=margin,
                usage=[event.prompt_tokens, event.generation_tokens])


def ask(model, arm, table, view):
    system, user, offered = prompt(arm, table, view)
    attrs = {
        "sentry.op": "gen_ai.chat", "gen_ai.operation.name": "chat",
        "gen_ai.agent.name": "Nightline", "gen_ai.provider.name": "mlx",
        "gen_ai.request.model": MODEL, "gen_ai.request.temperature": 0.0,
        "gen_ai.request.max_tokens": LIMIT[arm], "gen_ai.system_instructions": system,
        "gen_ai.input.messages": dump(messages("user", user)),
        "nightline.stage": VIEWS[view], "nightline.arm": arm,
    }
    if arm != "free":
        attrs["nightline.allowed"] = dump(offered)
    with sdk.start_span(name="chat " + MODEL, attributes=attrs) as span:
        r = generate(model, arm, system, user, offered)
        if r["margin"] is not None:
            span.set_attribute("nightline.row_margin", r["margin"])
        span.set_attributes({
            "gen_ai.response.model": MODEL, "gen_ai.response.finish_reasons": dump([r["finish"]]),
            "gen_ai.output.messages": dump(messages("assistant", r["text"])),
            "gen_ai.usage.input_tokens": r["usage"][0], "gen_ai.usage.output_tokens": r["usage"][1],
            "gen_ai.usage.total_tokens": sum(r["usage"]),
        })
    return r


def tool(name, arm, args, call):
    with sdk.start_span(name="execute_tool " + name, attributes={
            "sentry.op": "gen_ai.execute_tool", "gen_ai.operation.name": "execute_tool",
            "gen_ai.agent.name": "Nightline", "gen_ai.tool.name": name,
            "gen_ai.tool.call.arguments": dump(args), "nightline.arm": arm}) as span:
        result = call()
        span.set_attribute("gen_ai.tool.call.result", dump(result))
        return result


def predict(model, arm, key, rides, start, batch, rotation):
    # All three variants share a Sentry conversation, never a model prompt.
    case = Case(key, key, "08:30", QUESTION)
    before = perf_counter_ns()
    with turn(case, "say_when", batch) as root:
        table = tool("ARRIVALS", arm, dict(origin="Pier", destination="Hill"),
                     lambda: [{"arrive": r["arrive"]} for r in timetable(rides, start)])
        replies = [None] * 4
        for i in range(4):
            v = (i + rotation) % 4
            replies[v] = ask(model, arm, table, v)

        def match():
            return [resolve(arm, table, v, r["text"], r["finish"], r["margin"])
                    for v, r in enumerate(replies)]

        picks = tool("MATCH", arm, dict(table=table, replies=[r["text"] for r in replies]), match)
        tokens = sum(sum(r["usage"]) for r in replies)
        consistent = None not in picks and len(set(picks)) == 1
        result = "NO_MATCH" if picks[0] is None else "AB"[picks[0]]
        root.set_attributes({
            "gen_ai.output.messages": dump(messages("assistant", result)),
            "nightline.batch": batch, "nightline.model": MODEL, "nightline.arm": arm,
            "nightline.consistent": consistent, "nightline.misses": picks.count(None),
            "nightline.tokens": tokens, "nightline.choice": result, "nightline.rotation": rotation,
        })
        trace, root_id = root.trace_id, root.span_id
    elapsed = round((perf_counter_ns() - before) / 1e6, 3)
    return dict(key=key, arm=arm, replies=replies, picks=picks, tokens=tokens, ms=elapsed,
                rotation=rotation, trace=trace, root=root_id)


def check(row, spans, table, batch):
    assert len(spans) == 7
    checks, total = {}, 0
    arm, key = row["arm"], row["key"]
    for span in spans:
        assert span["status"] == "ok" and span["trace_id"] == row["trace"]
        a = {k: v["value"] for k, v in span["attributes"].items()}
        assert a["sentry.environment"] == "answers" and a["nightline.arm"] == arm
        assert a["gen_ai.conversation.id"] == f"nightline-{batch}-say_when-{key}"
        assert all(k.startswith(("gen_ai.", "nightline.", "sentry.")) for k in a)
        op = a["gen_ai.operation.name"]
        assert a["sentry.op"] == "gen_ai." + op
        if op == "invoke_agent":
            assert span["is_segment"] and span["span_id"] == row["root"]
            assert a["nightline.batch"] == batch and a["nightline.case"] == key
            assert a["nightline.tokens"] == row["tokens"] and a["nightline.misses"] == row["picks"].count(None)
            assert a["nightline.consistent"] == (None not in row["picks"] and len(set(row["picks"])) == 1)
            tag = "agent"
        else:
            assert not span["is_segment"] and span["parent_span_id"] == row["root"]
            if op == "chat":
                tag = a["nightline.stage"]
                v = VIEWS.index(tag)
                r = row["replies"][v]
                system, user, offered = prompt(arm, table, v)
                assert a["gen_ai.system_instructions"] == system
                assert a["gen_ai.input.messages"] == dump(messages("user", user))
                assert a["gen_ai.output.messages"] == dump(messages("assistant", r["text"]))
                assert a.get("nightline.allowed") == (None if arm == "free" else dump(offered))
                assert a.get("nightline.row_margin") == r["margin"]
                assert a["gen_ai.request.model"] == MODEL
                assert [a[f"gen_ai.usage.{k}_tokens"] for k in ("input", "output")] == r["usage"]
                total += a["gen_ai.usage.total_tokens"]
            else:
                assert op == "execute_tool"
                tag = a["gen_ai.tool.name"]
                expected = [{"arrive": r["arrive"]} for r in table] if tag == "ARRIVALS" else row["picks"]
                assert json.loads(a["gen_ai.tool.call.result"]) == expected
        assert tag not in checks
        checks[tag] = [span["span_id"], round(1000 * (span["end_timestamp"] - span["start_timestamp"]), 3)]
    assert set(checks) == {"agent", "ARRIVALS", "MATCH", *VIEWS} and total == row["tokens"]
    return checks


def run(path, directory, *, dsn="https://local@example.invalid/1"):
    """SDK outbox only. The default destination is a reserved invalid domain."""
    board = read(path)
    pairs = dict(cases(board))
    start = epoch(board["start"])
    batch, began = uuid4().hex[:10], utc(time())
    sdk.init(dsn=dsn, transport=Capture, traces_sample_rate=1.0, default_integrations=False,
             before_send_span=scrub, before_send=lambda event, hint: None,
             auto_session_tracking=False, send_client_reports=False, server_name="local",
             environment="answers", release="nightline@5.1", max_breadcrumbs=0)
    source = sdk.get_client().transport
    assert isinstance(source, Capture)
    model = load(MODEL, directory)
    records = []
    for i, (key, rides) in enumerate(pairs.items()):
        for j in range(len(ARMS)):
            idx = (i + j) % len(ARMS)
            records.append(predict(model, ARMS[idx], key, rides, start, batch, (i + idx) % 4))
    sdk.flush(timeout=45)
    groups = defaultdict(list)
    for span in source.spans:
        groups[span["trace_id"]].append(span)
    assert len(groups) == len(records) == len(pairs) * len(ARMS)
    for row in records:
        table = timetable(pairs[row["key"]], start)
        row["spans"] = check(row, groups[row["trace"]], table, batch)
    return dict(wave=board["wave"], source=sha256(path.read_bytes()).hexdigest(), model=MODEL,
                began=began, finished=utc(time()), batch=batch, runs=records), source


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("board", type=Path)
    p.add_argument("--weights", type=Path, default=Path("out/fleet") / MODEL)
    p.add_argument("--out", type=Path, default=Path("out/rail/answers.json"))
    args = p.parse_args()
    if not __debug__:
        p.error("Enable the checks by running without -O")
    records, _ = run(args.board, args.weights)
    write(args.out, records)
    print(len(records["runs"]), "offline traces")
