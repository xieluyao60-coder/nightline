"""Review a local Nightline suggestion before running a timetable or fare lookup."""
import argparse
from datetime import datetime

import sentry_sdk as sdk

from local_model import LocalModel
from policy import ROUTES, offer
from routing import request
from timetable import Case
from tracing import configure, validate


def describe(action):
    verb, station = action.split()
    label = "Next train from" if verb == "NEXT" else "Rail fare at"
    return f"{label} {station.title()}"


def confirm(proposal, read=input, write=print):
    """A suggestion cannot dispatch a tool. An explicit choice can override it."""
    write("Suggested lookup — " + (describe(proposal) if proposal else "none"))
    write("This fictional station kiosk only shows trains and rail fares.")
    for i, route in enumerate(ROUTES, 1):
        write(f" {i}  {describe(route)}" + ("   ← suggested" if route == proposal else ""))
    while True:
        try:
            value = read("Choose 1–6, or press Enter to cancel > ").strip()
        except EOFError:
            return None
        if not value:
            return None
        if value in {str(n) for n in range(1, len(ROUTES)+1)}:
            return ROUTES[int(value) - 1]
        write("Please enter a listed number or leave it blank.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Local MLX model directory")
    parser.add_argument("--when", default="2026-12-18 00:04", help="YYYY-MM-DD HH:MM on the fictional clock")
    parser.add_argument("question", help="Ask for a train or fare at Pier, Hill or Mill")
    args = parser.parse_args()
    try:
        when = datetime.strptime(args.when, "%Y-%m-%d %H:%M")
    except ValueError:
        parser.error("Pass --when in YYYY-MM-DD HH:MM format.")
    if when.year in (1, 9999) or not 0 < len(args.question.strip()) <= 300:
        parser.error("Choose a year from 2 to 9998 and a question of 1 to 300 characters.")
    case = Case("question", "kiosk", when.isoformat(" ", timespec="minutes"), args.question.strip())
    model = LocalModel(args.model) if offer(case.question, "bound").routes else None
    memory = configure(routing=True)
    result = request(model, case, "bound", "single", review=confirm)
    sdk.flush()
    validate(memory.spans, [result])
    print(result["answer"])
    print(result["tokens"], "tokens ·", int(bool(result["action"])), "tool calls · local only")


if __name__ == "__main__":
    main()
