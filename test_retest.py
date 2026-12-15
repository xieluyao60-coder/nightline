"""Guardrails for the second fresh test. The first test is regression material."""
from hashlib import sha256
import json
from unittest import TestCase

import audit_signal
from pairs import cases as old
from retest_bank import rotate
from service_context import check
from signal_bank import cases as first
from signal_dev import training
from study_cases import trials
from verify import replay


class GateRegression(TestCase):
    def test_unchanged_first_receipts(self):
        for path, digest in (
            (audit_signal.FILE, "fd6ed8c48926c9dc836a19fb5250318e8efcf7e547ddc08292d95c6535654501"),
            (audit_signal.VECTORS, "0a38d7b3be4f76a125929182fd9931285ad8e404bd25f3bd308db06bbcefa50c"),
        ):
            self.assertEqual(sha256(path.read_bytes()).hexdigest(), digest)
        data = json.loads(audit_signal.FILE.read_text())
        vectors = json.loads(audit_signal.VECTORS.read_text())
        self.assertEqual(audit_signal.audit(data, vectors)["invoke_agent"], 2592)
        report = audit_signal.compare(data)
        self.assertEqual(report["totals"]["signal"]["pairs"], 558)
        self.assertEqual(report["totals"]["scope"]["pairs"], 212)
        self.assertEqual(report["transitions"]["lost"], 22)

    def test_station_invariance_and_old_prompts(self):
        for bank in (list(old()), first()):
            for row in [*bank, *rotate(bank, 1), *rotate(bank, 2)]:
                gate = check(row.case.question)
                self.assertEqual(bool(gate.routes), bool(row.route), row.case.question)
                if row.route:
                    self.assertIn(row.route, gate.routes)
                    self.assertEqual(replay(row.route, row.case.when), row.case.expected)
        for row in trials():
            self.assertEqual(bool(check(row.case.question).routes), bool(row.route))
        for q, s, y in training():
            self.assertIn(y + " " + s, check(q).routes, q)

    def test_station_boundaries(self):
        for stop in ("Pier", "HILL", "mill"):
            for affix in ("Riverside", "Newmarket", "View", "Square", "Town", "Works"):
                for join in ("-", "‑", "—", " ", "_"):
                    for name in (stop + join + affix, affix + join + stop,
                                 affix + join + stop + join + "Lane"):
                        self.assertFalse(check(f"What's the fare at {name}?").routes, name)
            for when in ("departs", "leaves", "is leaving", "will depart", "goes from"):
                self.assertTrue(check(f"When is the next train that {when} {stop}?").routes)
            for item in ("souvenir", "monorail", "turret", "sailboat", "unicycle"):
                self.assertFalse(check(f"How much for a {item} at {stop}?").routes)
                self.assertFalse(check(f"When does the next {item} leave {stop}?").routes)

    def test_context_is_not_a_blanket_waiver(self):
        for q in ("I have my ticket. Is there a train out of Mill soon?",
                  "My friend paid the fare at Pier. What's the soonest I can be off?",
                  "I checked the departure time for Hill. What’s one ticket worth?",
                  "I'm at Pier, just me, how much is one ride?"):
            self.assertTrue(check(q).routes, q)
        for q in ("Tickets for two at Pier. What's the price?",
                  "We're on a bus at Mill. When is the next one?",
                  "At Hill tomorrow. How much do I pay?",
                  "I need a day pass at Pier. What's the cost?",
                  "When can I leave Pier Central?", "When can I get out of Hill on an express?",
                  "How much for a ticket from Mill? And when can I ride?"):
            self.assertFalse(check(q).routes, q)
