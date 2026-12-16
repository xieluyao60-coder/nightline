"""Manual Sentry 3 spans. Offline runs use an in-memory transport and a reserved domain."""
import json
from collections import Counter
from contextlib import contextmanager
import os
from urllib.parse import urlsplit

import sentry_sdk as sdk
from sentry_sdk.ai import set_conversation_id
from sentry_sdk.transport import Http2Transport, Transport

from local_model import NAME

AGENT = "Nightline"
TOOLS = [
    {"name": "NEXT", "description": "Next departures at a station within six hours."},
    {"name": "FARE", "description": "Ticket price in cents for a station."},
]


def dump(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=True)


def messages(role, text):
    return [{"role": role, "content": text}]


def scrub(span, hint):
    """Only the fixture, model and basic span metadata belong in this project."""
    allowed = ("gen_ai.", "nightline.", "sentry.")
    span["attributes"] = {k: v for k, v in span["attributes"].items() if k.startswith(allowed)}
    return span


class Memory(Transport):
    def __init__(self, options):
        super().__init__(options)
        self.spans = []

    def capture_envelope(self, envelope):
        context = envelope.headers["trace"]
        if not all(context.get(k) for k in ("trace_id", "public_key", "sample_rate")):
            raise AssertionError("Missing dynamic sampling context")
        for item in envelope:
            if item.type != "span":
                raise AssertionError(f"Unexpected telemetry type {item.type}")
            self.spans.extend(json.loads(item.get_bytes())["items"])


def configure(send=False, *, transport=None, routing=False, pairs=False, signal=False, retest=False,
              rail=False):
    """Give the SDK a class so it supplies project options to the transport."""
    if send:
        dsn = os.environ.get("NIGHTLINE_DSN", "")
        url = urlsplit(dsn)
        if not (url.scheme == "https" and url.username and not url.password
                and url.hostname and url.hostname.endswith(".sentry.io")
                and url.path[1:].isdigit() and not (url.query or url.fragment)):
            raise SystemExit("Set NIGHTLINE_DSN to your own Sentry SaaS project DSN")
    else:
        dsn = "https://local@example.invalid/1"
    delivery = (transport or Http2Transport) if send else Memory
    environment, version = ("routing", "2.0") if routing else ("synthetic", "1.0")
    if pairs:
        environment, version = "pairs", "3.0"
    if signal:
        environment, version = "signal", "4.0"
    if retest:
        environment, version = "retest", "4.1"
    if rail:
        environment, version = "rail", "5.0"
        if os.environ.get("NIGHTLINE_RAIL_STUDY") == "morning":
            environment, version = "morning", "5.3"
    sdk.init(
        dsn=dsn, transport=delivery, traces_sample_rate=1.0, default_integrations=False,
        before_send_span=scrub, before_send=lambda event, hint: None,
        auto_session_tracking=False, send_client_reports=False, server_name="local",
        environment=environment, release=f"nightline@{version}", max_breadcrumbs=0,
    )
    return None if send else sdk.get_client().transport


@contextmanager
def turn(case, mode, batch):
    with sdk.isolation_scope():
        # Isolation alone still inherits the previous propagation context.
        sdk.new_trace()
        # The four Pier questions share a kiosk session. Each variant has its own.
        set_conversation_id(f"nightline-{batch}-{mode}-{case.session}")
        with sdk.start_span(name=f"invoke_agent {AGENT}", attributes={
            "sentry.op": "gen_ai.invoke_agent",
            "gen_ai.operation.name": "invoke_agent",
            "gen_ai.agent.name": AGENT,
            "gen_ai.input.messages": dump(messages("user", f"{case.when} | {case.question}")),
            "nightline.case": case.key, "nightline.variant": mode,
            "nightline.clock": case.when,
        }) as parent:
            yield parent


def model_call(model, system, dialog, stage, *, allowed=None, name=NAME):
    request = [{"role": "assistant" if i % 2 else "user", "content": s}
               for i, s in enumerate(dialog)]
    attrs = {
        "sentry.op": "gen_ai.chat", "gen_ai.operation.name": "chat",
        "gen_ai.agent.name": AGENT, "gen_ai.provider.name": "mlx",
        "gen_ai.request.model": name, "gen_ai.request.temperature": 0.0,
        "gen_ai.request.max_tokens": 10,
        "gen_ai.input.messages": dump(request),
        "nightline.stage": stage,
    }
    if system:
        attrs["gen_ai.system_instructions"] = system
    else:
        attrs["nightline.instructions"] = "folded_into_first_user_message"
    if stage == "route":
        attrs["gen_ai.tool.definitions"] = dump(TOOLS)
    if allowed:
        attrs["nightline.allowed"] = dump(allowed)
    with sdk.start_span(name=f"chat {name}", attributes=attrs) as span:
        reply = model.chat(system, request, allowed=allowed) if allowed else model.chat(system, request)
        span.set_attributes({
            "gen_ai.response.model": name,
            "gen_ai.response.finish_reasons": dump([reply["finish"]]),
            "gen_ai.usage.input_tokens": reply["input"],
            "gen_ai.usage.output_tokens": reply["output"],
            "gen_ai.usage.total_tokens": reply["input"] + reply["output"],
            "gen_ai.output.messages": dump(messages("assistant", reply["text"])),
        })
    return {**reply, "dialog": request}


def tool_call(action, now, mode, invoke):
    verb, stop = action.split()
    args = dict(station=stop, now=now.isoformat(timespec="minutes"))
    with sdk.start_span(name=f"execute_tool {verb}", attributes={
        "sentry.op": "gen_ai.execute_tool", "gen_ai.operation.name": "execute_tool",
        "gen_ai.agent.name": AGENT, "gen_ai.tool.name": verb,
        "gen_ai.tool.call.arguments": dump(args), "nightline.variant": mode,
    }) as span:
        result = invoke(action, now, mode)
        span.set_attribute("gen_ai.tool.call.result", dump(result))
        if verb == "NEXT":
            span.set_attributes({
                "nightline.days": ", ".join(result["service_days"]),
                "nightline.matches": len(result["departures"]),
                "nightline.first": next((r["train"] for r in result["departures"]), "NONE"),
            })
    return result


def validate(spans, rows):
    """Check what left the SDK, including parent links and the exact token ledger."""
    expected = Counter()
    observed = Counter()
    for row in rows:
        expected.update(["invoke_agent"] + [e["op"] for e in row["events"]])
        group = [s for s in spans if s["trace_id"] == row["trace"]]
        assert len(group) == 1 + len(row["events"])
        roots = [s for s in group if s["is_segment"]]
        assert len(roots) == 1
        tokens = 0
        for s in group:
            attrs = {k: v["value"] for k, v in s["attributes"].items()}
            assert all(k.startswith(("sentry.", "gen_ai.", "nightline.")) for k in attrs)
            assert attrs["gen_ai.conversation.id"].startswith("nightline-")
            op = attrs["gen_ai.operation.name"]
            assert attrs["sentry.op"] == "gen_ai." + op
            if not s["is_segment"]:
                assert s["parent_span_id"] == roots[0]["span_id"]
            observed[op] += 1
            if op == "chat":
                tokens += attrs["gen_ai.usage.input_tokens"] + attrs["gen_ai.usage.output_tokens"]
        assert tokens == row["tokens"]
    assert expected == observed and sum(expected.values()) == len(spans)
    return dict(observed)
