"""Development tests independent of the fresh questions and hardware."""
import json
from pathlib import Path
from unittest import TestCase

from fleet import FLEET
from pairs import cases as old
from readout import project, weights
from signal_bank import development, template
from signal_dev import training
from signal_gate import check, choose
from study_cases import trials


class ServiceTest(TestCase):
    def test_old_gates(self):
        for trial in (*old(), *trials()):
            q = trial.case.question
            offer = check(q)
            self.assertEqual(bool(offer.routes), bool(trial.route), q)
            if trial.route:
                self.assertIn(trial.route, offer.routes)
                self.assertEqual(len(offer.routes), 2)

    def test_training_coverage(self):
        questions = list(training())
        self.assertEqual(len(questions), 136)
        self.assertEqual(len({template(q) for q, _, _ in questions}), 136)
        seen = development()
        for q, stop, label in questions:
            offer = check(q)
            self.assertIn(f"{label} {stop}", offer.routes, q)
            self.assertIn(template(q), seen)
        unsupported = json.loads(Path(__file__).with_name("intent_examples.json").read_text())["ASK"]
        for q in unsupported:
            self.assertFalse(check("At Mill, " + q).routes, q)

    def test_unknown_objects_and_qualifiers(self):
        for q in ("At Hill, how much for an alpaca?", "Price from Pier for a glider?",
                  "How much is a ride from Mill to the coast?", "Next train from rIVer-Hill?",
                  "How much at Mill Ω?", "How long does a ride take from Pier?",
                  "What time at Hill and what do I pay?", "At Hill, when does the train arrive?",
                  "At Pier, how much for 3 tickets?", "Is my next train at Mill on time?",
                  "At Mill, when do we get there?", "Two tickets at Pier. How much?"):
            self.assertFalse(check(q).routes, q)

    def test_price_and_time_in_context(self):
        for q, label in (("The fare is sorted at Pier, I'd just like the next train.", "NEXT"),
                         ("What will it set me back to board at Pier?", "FARE"),
                         ("How much time until the train from Pier?", "NEXT"),
                         ("How much money to catch the next ride from Pier?", "FARE")):
            self.assertEqual(check(q).text > 0, label == "NEXT", q)

    def test_readout_and_decision(self):
        self.assertEqual(weights().keys(), FLEET.keys())
        for head in weights().values():
            self.assertEqual(head["columns"], sorted(set(head["columns"])))
            self.assertEqual(len(head["columns"]), len(head["coefficients"]))
            self.assertGreater(len(head["columns"]), 100)
        head = dict(bias=.5, coefficients=[.2, .5])
        self.assertAlmostEqual(project([-2, -4], head), .2)
        self.assertAlmostEqual(project([-8, -10], head), .2)
        with self.assertRaises(ValueError):
            project([1], head)
        offer = check("Price from Pier?")
        self.assertEqual(choose(offer, "NEXT PIER", -.4)[0], "FARE PIER")
        self.assertEqual(choose(offer, "NEXT PIER", 1)[0], "NEXT PIER")
        for raw, probe in (("FARE MILL", 1), ("NEXT PIER", float("nan"))):
            with self.assertRaises(ValueError):
                choose(offer, raw, probe)
        with self.assertRaises(ValueError):
            choose(check("Missing station"), "NEXT PIER", .1)
