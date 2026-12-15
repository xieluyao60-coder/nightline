"""Run the fixed routing study. All SDK envelopes stay in memory unless --send is set."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median
from uuid import uuid4

import sentry_sdk as sdk
from sentry_sdk.transport import Http2Transport

from local_model import LocalModel, ROUTE
from policy import POLICIES, rules_only
from routing import request
from study_cases import trials
from tracing import Memory, configure, dump, messages, validate


class Capture(Memory):
    """Keep each real envelope for a checked, paced flush outside the timing window."""

    def __init__(self, options):
        super().__init__(options)
        self.envelopes = []

    def capture_envelope(self, envelope):
        super().capture_envelope(envelope)
        self.envelopes.append(envelope)


def pick_spans(row, spans):
    """Check the SDK wire values against the harness and retain only safe receipt fields."""
    out = {}
    for span in spans:
        attrs = {k: v["value"] for k, v in span["attributes"].items()}
        op = attrs["gen_ai.operation.name"]
        if op in out:
            raise ValueError("Repeated operation in a single-turn route")
        out[op] = span["span_id"]
        if op == "invoke_agent":
            for key in ("gate", "choice", "case", "outcome", "tokens"):
                if attrs[f"nightline.{key}"] != row[key]:
                    raise ValueError(f"Span mismatch for {key}")
            if attrs["nightline.called"] != bool(row["action"]):
                raise ValueError("Call flag mismatch")
        elif op == "chat":
            if json.loads(attrs["gen_ai.output.messages"])[0]["content"] != row["reply"]:
                raise ValueError("Reply mismatch")
            if attrs["gen_ai.usage.total_tokens"] != row["tokens"]:
                raise ValueError("Usage mismatch")
        elif op == "execute_tool":
            if json.loads(attrs["gen_ai.tool.call.result"]) != row["events"][-1]["result"]:
                raise ValueError("Tool result mismatch")
        else:
            raise ValueError("Unexpected operation")
    return out


def receipt(row, spans):
    record = {k: row[k] for k in ("trace", "ms", "gate", "reply", "action", "choice", "outcome")}
    chat = row["events"][0] if row["events"] else {}
    record.update(input=chat.get("input", 0), output=chat.get("output", 0),
                  spans=pick_spans(row, spans))
    return record


def measure(model, questions, batch):
    results = []
    for i, trial in enumerate(questions):
        for j in range(len(POLICIES)):
            policy = POLICIES[(i+j) % len(POLICIES)]
            results.append(request(model, trial.case, policy, batch, trial=trial))
    return results


def package(rows, spans, questions, batch):
    by_trace = defaultdict(list)
    for span in spans:
        by_trace[span["trace_id"]].append(span)
    index = {(r["case"], r["policy"]): r for r in rows}
    if len(index) != len(questions) * len(POLICIES) or len(by_trace) != len(rows):
        raise ValueError("Incomplete or duplicate recording")
    records = []
    for t in questions:
        c = t.case
        turns = {}
        for policy in POLICIES:
            row = index[c.key, policy]
            turns[policy] = receipt(row, by_trace[row["trace"]])
        records.append(dict(key=c.key, split=t.split, phrase=t.phrase, question=c.question,
                            when=c.when, target=t.route, expected=c.expected,
                            rules=rules_only(c.question), turns=turns))
    return {"batch": batch, "records": records}


def run(directory, send=False, *, batch=None):
    model = LocalModel(directory)
    model.chat(ROUTE, messages("user", "Next train from Pier?"))
    batch = batch or uuid4().hex[:10]
    configure(send, transport=Capture, routing=True)
    capture = sdk.get_client().transport
    questions = list(trials())
    rows = measure(model, questions, batch)
    sdk.flush(timeout=30)
    print("Checked SDK spans", validate(capture.spans, rows))
    for key in ("pilot", "fresh", "unknown", "either", "absent", "limit"):
        ids = {t.case.key for t in questions if t.split == key}
        for p in POLICIES:
            group = [r for r in rows if r["policy"] == p and r["case"] in ids]
            print(key, p, dict(Counter(r["outcome"] for r in group)),
                  sum(r["tokens"] for r in group), "tokens", median(r["ms"] for r in group), "ms")
    return package(rows, capture.spans, questions, batch), capture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--out", type=Path, default=Path("out/routing.json"))
    parser.add_argument("--send", action="store_true",
                        help="Send the 648 synthetic turns to your Sentry project after timing")
    args = parser.parse_args()
    report, capture = run(args.model, args.send)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_text(dump(report) + "\n", encoding="utf-8")
    print("Routing batch", report["batch"], "saved to", args.out)
    if args.send:
        transport = Http2Transport(capture.options)
        for envelope in capture.envelopes:
            transport.capture_envelope(envelope)
            transport.flush(timeout=40)
        print("Check indexing in Sentry. Filter agent spans by nightline.batch", report["batch"])


if __name__ == "__main__":
    main()
