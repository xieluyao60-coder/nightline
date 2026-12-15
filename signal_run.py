"""Measure the frozen Scope and Signal routes on the same questions with the Sentry SDK."""
import argparse
from collections import defaultdict
from dataclasses import replace
import json
from pathlib import Path
from time import perf_counter_ns
from uuid import uuid4

import sentry_sdk as sdk

from fleet import FLEET, load, prompt
from pair_run import execute as original
from readout import Observe, project, weights
from routing import grade, serve
from routing_study import Capture, receipt
from scope_gate import pocket
from signal_bank import cases
from signal_gate import check, choose
from tracing import configure, dump, messages, model_call, turn, validate

ARMS = ("scope", "signal")


def route(model, name, question, *, contract=check):
    """No trial metadata or partner. A proposal and the final action are distinct."""
    offer = contract(question)
    if not offer.routes:
        return dict(gate=offer.reason, action=None, reply=None, events=[],
                    text=None, probe=None, margin=None, features=None)
    head = weights()[name]
    observer = Observe(model, head["columns"])
    system, dialog = prompt(name, question)
    reply = model_call(observer, system, dialog, "route", allowed=offer.routes, name=name)
    # Quantize before projection so the public audit can replay the exact arithmetic.
    features = [round(x, 6) for x in observer.values]
    probe = round(project(features, head), 6)
    action, margin = choose(offer, reply["text"], probe)
    return dict(gate=offer.reason, action=action, reply=reply["text"], events=[{"op": "chat", **reply}],
                text=offer.text, probe=probe, margin=margin, features=features)


def execute(model, name, trial, batch, *, variant="signal", contract=check):
    case = replace(trial.case, session=name + "-" + trial.phrase)
    start = perf_counter_ns()
    with turn(case, variant, batch) as root:
        row = route(model, name, case.question, contract=contract)
        action = row["action"]
        if action:
            result, choice, answer = serve(action, case.when)
            row["events"].append({"op": "execute_tool", "result": result})
            root.set_attributes({"nightline." + k: row[k] for k in ("text", "probe", "margin")})
        else:
            choice, answer = "ASK", "I can check one station for the next departure or a single fare."
        outcome = grade(action, choice, trial)
        tokens = sum(e.get("input", 0) + e.get("output", 0) for e in row["events"])
        root.set_attributes({
            "gen_ai.output.messages": dump(messages("assistant", answer)),
            "nightline.batch": batch, "nightline.pair": trial.phrase, "nightline.model": name,
            "nightline.gate": row["gate"], "nightline.called": bool(action),
            "nightline.proposal": row["reply"] or "ASK", "nightline.revised": row["reply"] != action,
            "nightline.action": action or "ASK", "nightline.choice": choice, "nightline.tokens": tokens,
            "nightline.outcome": outcome, "nightline.split": trial.split,
            "nightline.expected": trial.route or "ASK",
            "nightline.fault": {"unanswered": "blocked", "false_call": "admitted",
                                "wrong": "route"}.get(outcome, "ok"),
        })
        trace = root.trace_id
    elapsed = round((perf_counter_ns() - start) / 1e6, 3)
    return dict(**row, trace=trace, case=case.key, model=name, policy=variant, ms=elapsed,
                choice=choice, outcome=outcome, tokens=tokens)


def checked_record(row, spans, trial, batch):
    record = receipt(row, spans)
    name, arm, case = row["model"], row["policy"], trial.case
    elapsed = {}
    for span in spans:
        a = {k: v["value"] for k, v in span["attributes"].items()}
        operation = a["gen_ai.operation.name"]
        elapsed[operation] = round((span["end_timestamp"] - span["start_timestamp"]) * 1000, 3)
        if operation == "invoke_agent":
            fields = dict(batch=batch, pair=trial.phrase, model=name, variant=arm, split=trial.split,
                          action=row["action"] or "ASK", expected=trial.route or "ASK")
            if arm in ("signal", "signal_v2", "counter_mlx"):
                fields.update(proposal=row["reply"] or "ASK", revised=row["reply"] != row["action"])
                for key in ("text", "probe", "margin"):
                    record[key] = row[key]
                    if row["action"]:
                        fields[key] = row[key]
            if any(a["nightline." + k] != v for k, v in fields.items()):
                raise ValueError("Wrong agent attributes")
            request = messages("user", f"{case.when} | {case.question}")
            if json.loads(a["gen_ai.input.messages"]) != request:
                raise ValueError("Wrong agent input")
        elif operation == "chat":
            system, dialog = prompt(name, case.question)
            expected = [{"role": "assistant" if i % 2 else "user", "content": text}
                        for i, text in enumerate(dialog)]
            if (a["gen_ai.request.model"] != name or a["gen_ai.response.model"] != name
                    or a.get("gen_ai.system_instructions") != system
                    or json.loads(a["gen_ai.input.messages"]) != expected
                    or a["gen_ai.usage.input_tokens"] != record["input"]
                    or a["gen_ai.usage.output_tokens"] != record["output"]):
                raise ValueError("Wrong prompt, model or token usage")
        elif operation == "execute_tool":
            verb, stop = row["action"].split()
            args = {"station": stop, "now": case.when.replace(" ", "T")}
            if a["gen_ai.tool.name"] != verb or json.loads(a["gen_ai.tool.call.arguments"]) != args:
                raise ValueError("The executed call differs from the selected route")
    return dict(**record, span_ms=elapsed)


def pack(rows, spans, questions, names, batch, *, arms=ARMS):
    group = defaultdict(list)
    for span in spans:
        group[span["trace_id"]].append(span)
    index = {(r["case"], r["model"], r["policy"]): r for r in rows}
    count = len(arms) * len(questions) * len(names)
    if not (len(index) == len(rows) == len(group) == count):
        raise ValueError("Incomplete SDK capture")
    records, features = [], {}
    for trial in questions:
        case = trial.case
        runs = {}
        for name in names:
            runs[name] = {}
            for arm in arms:
                row = index[case.key, name, arm]
                runs[name][arm] = checked_record(row, group[row["trace"]], trial, batch)
                if row.get("features"):
                    features[row["trace"]] = row["features"]
        records.append(dict(key=case.key, pair=trial.phrase, question=case.question,
                            when=case.when, target=trial.route, expected=case.expected, runs=runs))
    return dict(batch=batch, models=list(names), records=records), features


def run(directories, send=False, *, development=False):
    if development:
        if send:
            raise ValueError("Development runs stay in memory")
        from pairs import cases as old_pairs
        questions = list(old_pairs())
    else:
        questions = cases()
    batch = uuid4().hex[:10]
    pocket()
    weights()
    configure(send, transport=Capture, signal=True)
    capture = sdk.get_client().transport
    rows = []
    for name, directory in directories.items():
        print("Measuring", name, flush=True)
        model = load(name, directory)
        for i, trial in enumerate(questions):
            for j in range(2):
                if (i + i // 2 + j) % 2:
                    rows.append(execute(model, name, trial, batch))
                else:
                    rows.append(original(model, name, trial, "scope", batch))
        del model
    sdk.flush(timeout=30)
    print("SDK spans", validate(capture.spans, rows), flush=True)
    data, features = pack(rows, capture.spans, questions, directories, batch)
    return data, features, capture


def main():
    parser = argparse.ArgumentParser(description="Run in memory, without sending telemetry.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--weights", type=Path, default=Path("out/fleet"))
    source.add_argument("--paths", type=Path, help="Local JSON mapping checkpoint names to directories")
    parser.add_argument("--model", choices=FLEET, action="append", help="Default: all nine")
    parser.add_argument("--development", action="store_true", help="Replay the earlier 24 pairs")
    parser.add_argument("--out", type=Path, default=Path("out/signal"))
    args = parser.parse_args()
    paths = json.loads(args.paths.read_text()) if args.paths else {}
    dirs = {n: Path(paths.get(n, args.weights / n)) for n in args.model or FLEET}
    data, features, _ = run(dirs, development=args.development)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "signal.json").write_text(dump(data) + "\n")
    (args.out / "vectors.json").write_text(dump(features) + "\n")
    print("Local replay", data["batch"], args.out)


if __name__ == "__main__":
    main()
