"""Measure each question, even if no tool or model is ever called."""
from datetime import datetime
from time import perf_counter_ns

from local_model import EXAMPLES, ROUTE
from policy import ROUTES, offer
from timetable import run_tool
from tracing import dump, messages, model_call, tool_call, turn


def serve(action, when, mode="direct"):
    """Run only a validated call. Return a compact code and a passenger-facing result."""
    result = tool_call(action, datetime.fromisoformat(when), mode, run_tool)
    if "cents" in result:
        price = f"{result['cents']} cents"
        return result, price, price
    if not result["departures"]:
        return result, "NONE", "No service in the next six hours."
    first = result["departures"][0]
    return result, first["train"], f"{first['train']} departs {first['at'].replace('T', ' ')}."


def grade(action, choice, trial):
    if not trial.route:
        return "false_call" if action else "withheld"
    if not action:
        return "unanswered"
    return "correct" if action == trial.route and choice == trial.case.expected else "wrong"


def request(model, case, policy, batch, *, trial=None, review=None):
    """The policy receives only the question. Evaluation labels are added after execution."""
    if trial is not None and review is not None:
        raise ValueError("The measured study must run without manual corrections")
    start = perf_counter_ns()
    events = []
    with turn(case, policy, batch) as root:
        options = offer(case.question, policy)
        output = None
        if options.routes != ():
            prediction = model_call(model, ROUTE, [*EXAMPLES, case.question], "route",
                                    allowed=options.routes)
            output = prediction["text"]
            if options.routes is not None and output not in options.routes:
                raise ValueError("Model reply is outside the permitted routes")
            events.append({"op": "chat", **prediction})
        proposal = output if output in ROUTES else None
        action = proposal
        if review is not None:
            action = review(proposal)
            if action is not None and action not in ROUTES:
                raise ValueError("Choose one of the six displayed calls or cancel")
            root.set_attributes({"nightline.proposal": proposal or "ASK",
                                 "nightline.review": "cancel" if action is None else
                                 "accept" if action == proposal else "select"})
        if action:
            result, choice, answer = serve(action, case.when)
            events.append({"op": "execute_tool", "result": result})
        else:
            choice = "ASK"
            answer = ("No lookup made." if review is not None else
                      "Please name one station (Pier, Mill or Hill) and ask for the next train or fare.")

        tokens = sum(e.get("input", 0) + e.get("output", 0) for e in events)
        root.set_attributes({
            "gen_ai.output.messages": dump(messages("assistant", answer)),
            "nightline.gate": options.reason, "nightline.batch": batch,
            "nightline.model_output": output if output is not None else "(skipped)",
            "nightline.action": action or "ASK", "nightline.called": bool(action),
            "nightline.choice": choice, "nightline.tokens": tokens,
        })
        outcome = None
        if trial is not None:
            outcome = grade(action, choice, trial)
            root.set_attributes({
                "nightline.split": trial.split, "nightline.outcome": outcome,
                "nightline.expected": trial.route or "ASK",
                "nightline.correct": outcome in ("correct", "withheld"),
            })
        trace = root.trace_id
    elapsed = round((perf_counter_ns() - start) / 1e6, 3)
    return dict(trace=trace, case=case.key, policy=policy, ms=elapsed, events=events,
                gate=options.reason, action=action, reply=output, choice=choice, answer=answer,
                outcome=outcome, tokens=tokens)
