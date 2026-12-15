"""Machine-check every published pair and the claims made from it."""
import copy
from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase

from audit_pairs import FILE, audit, compare, diagnose
from fleet import FLEET
from pairs import cases
from regression import report
from study_cases import trials


class PairTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(FILE.read_text())

    def test_measurement_and_spans(self):
        self.assertEqual(sha256(FILE.read_bytes()).hexdigest(),
                         "f0b9b273922fcd658692eba32989d339f101dd7e485486ccd8c1ffb187a803dd")
        self.assertEqual(set(self.data["models"]), FLEET.keys())
        self.assertEqual(audit(self.data), {
            "invoke_agent": 864, "chat": 603, "execute_tool": 603, "tokens": 60013,
            "correct": 294, "wrong": 93, "false_call": 216, "unanswered": 45, "withheld": 216})
        report = compare(self.data)
        for mode, pairs, correct, false, tokens in (
                ("bound", 8, 137, 171, 35002), ("scope", 125, 157, 45, 25011)):
            for field, expected in [("pairs", pairs), ("correct", correct), ("false_call", false),
                                    ("tokens", tokens)]:
                self.assertEqual(sum(s[mode][field] for s in report.values()), expected)
        self.assertEqual({name for name, r in report.items() if r["scope"]["pairs"] > r["local"]["pairs"]},
                         {"granite-4.0-h-1b-4bit"})
        self.assertTrue(all(row["local"]["pairs"] == 17 for row in report.values()))

    def test_identical_paths_and_counterexamples(self):
        diffs = diagnose(self.data)
        self.assertEqual(diffs["paths"], {"same_route": 216, "closed": 135, "opened": 36,
                                         "both_held": 45})
        self.assertEqual(diffs["transitions"]["closed correct -> unanswered"], 7)
        self.assertEqual(diffs["transitions"]["closed false_call -> withheld"], 126)
        self.assertEqual(diffs["transitions"]["opened unanswered -> wrong"], 9)
        for m in self.data["models"]:
            failures = {q["key"] for q in self.data["records"]
                        if q["runs"][m]["scope"]["outcome"] == "false_call"}
            self.assertEqual(failures, {"p06b", "p08b", "p15b", "p18b", "p22b"})

    def test_tampering_is_detected(self):
        sample = self.data["models"][0]
        for attr, value in [("gate", "stopped"), ("outcome", "unanswered"), ("choice", "FAKE"),
                            ("output", -1), ("spans", {}), ("trace", "duplicate")]:
            data = copy.deepcopy(self.data)
            data["records"][0]["runs"][sample]["scope"][attr] = value
            with self.assertRaises(ValueError):
                audit(data)
        data = copy.deepcopy(self.data)
        data["records"].pop()
        with self.assertRaises(ValueError):
            audit(data)

    def test_new_bank(self):
        bank = list(cases())
        self.assertEqual(len({q.case.question for q in bank}), 48)
        self.assertTrue({q.case.question for q in bank}.isdisjoint({q.case.question for q in trials()}))
        for left, right in zip(bank[::2], bank[1::2]):
            self.assertEqual(left.phrase, right.phrase)
            self.assertEqual(left.case.when, right.case.when)
            self.assertTrue(left.route and not right.route)

    def test_old_questions_only_count_as_regression(self):
        records = json.loads((Path(__file__).parent / "evidence" / "regression.json").read_text())
        self.assertEqual(records.keys(), FLEET.keys())
        stats = report(records)
        qwen = stats["Qwen3-0.6B-4bit"]
        self.assertEqual((qwen["bound"]["fresh.correct"], qwen["scope"]["fresh.correct"]), (55, 67))
        for row in stats.values():
            self.assertEqual(row["scope"]["stations.withheld"], 60)
            self.assertEqual(row["scope"]["limit.withheld"], 12)
            self.assertEqual(row["bound"]["limit.false_call"], 6)
