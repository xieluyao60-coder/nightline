"""Delayed results get a separate linked Sentry span. Never reopen the agent trace."""
from collections import Counter
from time import time

import sentry_sdk as sdk

from rail_board import utc
from rail_score import summarize_run
from routing_study import Capture
from tracing import configure


def link(predictions, results, *, capture=False):
    if predictions["wave"] != results["wave"]:
        raise ValueError("Wrong observations")
    configure(capture, transport=Capture, rail=True)
    transport = sdk.get_client().transport
    if capture and not isinstance(transport, Capture):
        raise RuntimeError("A local outbox is required")
    rows = {}
    began = utc(time())
    for row in predictions["runs"]:
        result = results["scores"][row["key"]]
        parent = dict(trace_id=row["trace"], span_id=row["root"], sampled=True)
        fields = dict(batch=predictions["batch"], case=row["key"], model=row["model"],
                      forecast=row["trace"], pattern=row["pattern"], revised=row["revised"],
                      observed=result["status"], **summarize_run(row, result))
        loss = result["loss"]
        if loss is not None:
            fields.update(before_s=loss[row["proposed"]], after_s=loss[row["choice"]])
        attrs = {"nightline." + key: value for key, value in fields.items()}
        with sdk.isolation_scope():
            sdk.new_trace()
            with sdk.start_span(name="Score observed arrivals", links=[parent], attributes={
                    "sentry.op": "rail.settle", **attrs}) as span:
                rows[span.trace_id] = dict(parent=parent, attrs=attrs)
    sdk.flush(timeout=30)
    assert len(transport.spans) == len(rows) == len(predictions["runs"])
    receipts, counts = {}, Counter()
    for span in transport.spans:
        assert span["is_segment"] and span["status"] == "ok"
        row = rows.pop(span["trace_id"])
        a = {k: v["value"] for k, v in span["attributes"].items()}
        assert all(a[k] == v for k, v in row["attrs"].items())
        assert span["links"] == [row["parent"]]
        assert a["sentry.op"] == "rail.settle" and "gen_ai.operation.name" not in a
        receipts[a["nightline.forecast"]] = [span["trace_id"], span["span_id"],
                                            span["links"][0]["span_id"]]
        counts[a["nightline.effect"]] += 1
    assert not rows and len(receipts) == len(predictions["runs"])
    return dict(wave=results["wave"], began=began, finished=utc(time()), batch=predictions["batch"],
                effects=dict(counts), links=receipts), transport
