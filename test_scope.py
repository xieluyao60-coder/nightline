"""Regression and contract checks. The earlier challenge set is now training data."""
from unittest import TestCase

from scope_gate import check, classify, focus, pocket, train, words
from study_cases import trials


class ScopeTest(TestCase):
    def test_published_model_retrains_without_hidden_inputs(self):
        self.assertEqual(train(), pocket())

    def test_development_replay(self):
        for trial in trials():
            option, proposal, _ = check(trial.case.question)
            self.assertEqual(proposal, trial.route, trial.case.key)
            self.assertEqual(bool(option.routes), bool(trial.route))
            if option.routes:
                self.assertEqual(len(option.routes), 2)
                self.assertIn(trial.route, option.routes)

    def test_focus_excludes_the_preamble_but_keeps_station_checks(self):
        self.assertEqual(focus("I'm at the platform. What is the fare?"), "What is the fare?")
        self.assertEqual(check("I'm at Pier. What is the fare at Hill?")[0].routes, ())
        self.assertEqual(check("I'm at Pier. What time does the counter close?")[0].routes, ())

    def test_unknowns(self):
        for q in ("", "Hi", "Pier", "Fare at Pier West", "The cost of parking at Mill",
                  "When is the last train at Pier?", "When is the next train at Hill or Quay?",
                  "What is the fare and next departure from Pier?"):
            self.assertIsNone(check(q)[1], q)

    def test_normalization_and_unseen_token(self):
        self.assertEqual(words("L’éTé"), ["l", "ete"])
        self.assertEqual(classify(["zzwpr"])[0], "ASK")
        self.assertEqual(classify(words("Prochain métro"))[0], "NEXT")
        self.assertEqual(classify(words("Le prix du ticket"))[0], "FARE")
