"""Ask the local Nightline agent one new question. No network transport or answer key."""
import argparse
from datetime import datetime

import sentry_sdk as sdk

from local_model import LocalModel
from run import run_case
from timetable import Case
from tracing import configure, validate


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
    model = LocalModel(args.model)
    memory = configure()
    result = run_case(model, case, "direct", "single")
    sdk.flush()
    validate(memory.spans, [result])
    print("Model route", repr(result["events"][0]["text"]))
    print(result["answer"])
    print(result["tokens"], "tokens, local only")


if __name__ == "__main__":
    main()
