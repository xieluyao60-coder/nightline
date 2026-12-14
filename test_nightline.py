import json
from datetime import datetime, timedelta
import unittest

import sentry_sdk as sdk

from run import run_case
from timetable import (Call, Case, CALLS, CASES, MODES, WINDOW, departures, evaluate_answer,
                       run_tool, search_days)
from tracing import configure, validate


class ClockTest(unittest.TestCase):
    def test_after_midnight_reproduction(self):
        now = datetime(2026, 12, 18, 0, 4)
        _, before = departures("PIER", now, "calendar")
        days, after = departures("PIER", now, "merged")
        self.assertEqual([r["train"] for r in before], ["LARK"])
        self.assertEqual(days, ["2026-12-17", "2026-12-18"])
        self.assertEqual([r["train"] for r in after], ["MOSS", "CROW", "LARK"])
        self.assertEqual(after[0], {"train": "MOSS", "service": "2026-12-17",
                                    "clock": "24:17", "at": "2026-12-18T00:17"})

    def test_rollovers(self):
        self.assertEqual(Call("HILL", "TEST", "2024-02-28", "24:01").instant,
                         datetime(2024, 2, 29, 0, 1))
        self.assertEqual(Call("HILL", "TEST", "2026-12-31", "47:59").instant,
                         datetime(2027, 1, 1, 23, 59))
        for clock in ("48:00", "-1:00", "26:60"):
            with self.assertRaises(ValueError):
                Call("PIER", "TEST", "2026-12-31", clock)

    def test_inclusive_boundaries(self):
        fixed = datetime.fromisoformat("2026-12-18 00:17")
        for t, expected in [(fixed, 1), (fixed - WINDOW, 1),
                            (fixed + timedelta(seconds=1), 0),
                            (fixed - WINDOW - timedelta(seconds=1), 0)]:
            self.assertEqual(len(departures("PIER", t, "direct", [CALLS[2]])[1]), expected)

    def test_sort_by_instant_then_code(self):
        calls = [Call("PIER", "Z", "2026-12-17", "24:17"),
                 Call("PIER", "B", "2026-12-18", "00:16"),
                 Call("PIER", "A", "2026-12-18", "00:17")]
        _, rows = departures("PIER", datetime(2026, 12, 17, 23), "direct", calls)
        self.assertEqual([r["train"] for r in rows], ["B", "A", "Z"])

    def test_every_minute_against_full_scan(self):
        # An independent absolute-time fixture avoids relying on Call.instant in the oracle.
        oracle = {"MOSS": "2026-12-18 00:17", "CROW": "2026-12-18 01:13",
                  "LARK": "2026-12-18 05:31", "PINE": "2026-12-18 06:10",
                  "OAK": "2026-12-19 00:10", "BLUE": "2026-12-19 00:24"}
        visits = [(k, datetime.fromisoformat(v)) for k, v in oracle.items()]
        for i in range(48 * 60):
            t = datetime(2026, 12, 17, 12) + timedelta(minutes=i)
            expected = [k for k, stamp in visits if t <= stamp <= t + WINDOW]
            for mode in ("direct", "merged"):
                rows = departures("PIER", t, mode)[1]
                self.assertEqual([r["train"] for r in rows], expected)

    def test_reject_unknown_actions_and_output(self):
        now = datetime(2026, 12, 18)
        for action in ("SKIP PIER", "NEXT UNKNOWN", "NEXT PIER EXTRA", ""):
            with self.assertRaises(ValueError):
                run_tool(action, now, "direct")
        with self.assertRaises(ValueError):
            search_days(now, "experimental")
        self.assertEqual(evaluate_answer("00", [{"train": "LIME"}]), "INVALID")
        self.assertEqual(evaluate_answer("NONE", [{"train": "LIME"}]), "INVALID")
        self.assertEqual(evaluate_answer("NONE", []), "NONE")


class StandIn:
    """Deterministic unit test stub. The benchmark runner always uses the local model."""
    def chat(self, system, messages):
        user = messages[-1]["content"]
        if "Route the request" in system:
            stop = next(x for x in ("PIER", "MILL", "HILL") if x in user.upper())
            text = ("FARE " if "ticket" in user else "NEXT ") + stop
        else:
            text = user.split()[0]
        return {"text": text, "input": 7, "output": 2, "finish": "stop"}


class InstrumentationTest(unittest.TestCase):
    def test_ungraded_request_stays_local(self):
        sink = configure()
        case = Case("question", "kiosk", "2026-12-18 00:24", "Next at Pier?")
        row = run_case(StandIn(), case, "direct", "single")
        sdk.flush()
        self.assertIsNone(row["correct"])
        self.assertEqual(row["choice"], "CROW")
        self.assertEqual(validate(sink.spans, [row]), {"chat": 1, "execute_tool": 1, "invoke_agent": 1})
        for span in sink.spans:
            self.assertNotIn("nightline.correct", span["attributes"])
            self.assertNotIn("nightline.expected", span["attributes"])

    def test_actual_sdk_offline(self):
        sink = configure(False)
        rows = [run_case(StandIn(), case, mode, "unit") for case in CASES for mode in MODES]
        sdk.flush()
        self.assertEqual(len({r["trace"] for r in rows}), 30)
        self.assertEqual(validate(sink.spans, rows),
                         {"invoke_agent": 30, "chat": 48, "execute_tool": 30})
        self.assertTrue(all(r["correct"] for r in rows if r["mode"] != "calendar"))
        self.assertEqual(sum(not r["correct"] for r in rows), 6)
        report = json.dumps(sink.spans)
        for key in ("process.command_args", "thread.id", "server.address", "/Users/", "ingest."):
            self.assertNotIn(key, report)
        self.assertNotIn("@", report.replace("nightline@1.0", ""))
        sessions = {s["attributes"]["gen_ai.conversation.id"]["value"] for s in sink.spans}
        self.assertEqual(len(sessions), len({q.session for q in CASES}) * len(MODES))


if __name__ == "__main__":
    unittest.main()
