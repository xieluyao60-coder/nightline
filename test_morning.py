"""Publication and scoring invariants for the second day. No network calls."""
from copy import deepcopy
from itertools import product
import unittest

from audit_morning import arrival_status, check_snapshot, delay_test
from audit_rail import MORNING_PLAN, REPO, check_board
from rail_board import epoch, read, utc, EVIDENCE
from rail_score import settle


class Morning(unittest.TestCase):
    def test_cutoff_is_earliest_of_all_four_departures(self):
        rides = [dict(id="x", dep=101), dict(id="y", dep=111)]
        for actual, scheduled in product((90, 100, 115), (98, 105)):
            rides[0]["dep"] = scheduled
            facts = [dict(status="observed", left=actual, reached=120),
                     dict(status="observed", left=99, reached=118)]
            item = dict(rides=rides, facts=facts)
            for t in (80, 89, 90, 97, 98, 99, 100, 105, 112, 116):
                d, margins = arrival_status(item, t)
                self.assertEqual(d, min(actual, scheduled, 99, 111) - t)
                self.assertEqual(margins, [2, 0])
                score = settle(rides, dict(zip(("x", "y"), facts)), t)
                self.assertEqual(score["status"] == "observed", d > 0)
                self.assertEqual(score["loss"], margins if d > 0 else None)

    def test_missing_call_and_exact_tie(self):
        item = dict(rides=[dict(dep=20), dict(dep=25)],
                    facts=[dict(status="observed", left=21, reached=38),
                           dict(status="observed", left=24, reached=38)])
        self.assertEqual(arrival_status(item, 19), (1, [0, 0]))
        for reason in ("changed", "cancelled", "missing", "invalid"):
            item["facts"][0]["status"] = reason
            self.assertEqual(arrival_status(item, 19), (None, None))

    def test_simulated_delay_cannot_rescue_a_late_answer(self):
        rows = [dict(slack=s, win=ok) for s, ok in
                [(None, False), (-1, True), (0, True), (1, True), (14, False), (21, True)]]
        self.assertEqual(delay_test(rows), dict(all=6, resolved=3, correct=2))
        self.assertEqual(delay_test(rows, 1), dict(all=6, resolved=2, correct=1))
        self.assertEqual(delay_test(rows, 20), dict(all=6, resolved=1, correct=1))
        self.assertEqual(delay_test(rows, 21), dict(all=6, resolved=0, correct=0))
        for delay in (-1, False, 0.5, "0"):
            with self.assertRaises(ValueError):
                delay_test(rows, delay)

    def test_dates_cannot_be_swapped(self):
        board = read(EVIDENCE / "w1-board.json")
        check_board(board)
        board["wave"] = "m1"
        with self.assertRaises(AssertionError):
            check_board(board)
        board["wave"] = "w1"
        board["start"] = utc(epoch(board["start"]) + 1800)
        with self.assertRaises(AssertionError):
            check_board(board)

    def test_plan_receipt_is_fixed(self):
        plan = dict(headSha=MORNING_PLAN, databaseId=49705289472, createdAt="2026-12-16T02:53:00Z",
                    url=REPO + "/actions/runs/49705289472", conclusion="success", status="completed")
        check_snapshot(plan)
        for field in plan:
            changed = deepcopy(plan)
            changed[field] = None
            with self.assertRaises(AssertionError):
                check_snapshot(changed)


if __name__ == "__main__":
    unittest.main()
