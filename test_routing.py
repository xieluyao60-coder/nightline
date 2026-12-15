"""Run the routing checks offline, using real Sentry SDK spans and no model downloads."""
from collections import Counter
from copy import deepcopy
from datetime import date
import hashlib
import json
import unittest

import sentry_sdk as sdk

from decoder_probe import STORED, verify_scores
from examples import CONTROLS, NAMES
from kiosk import confirm
from lille import by_service_day, first, indexes, service_seconds
from local_model import token_menu
from policy import ROUTES, offer, rules_only
from replicate import evaluate, MODELS, original, QWEN
from routing import request
from routing_study import receipt
from study_cases import trials
from tracing import configure, validate
from verify import audit, DOCS, HASHES, RECORDING, unanswered_pilot

QUESTIONS = {t.case.key: t for t in trials()}


class RoutingTest(unittest.TestCase):
    def test_station_and_cue_checks(self):
        self.assertEqual(offer("When can I leave Hill or Mill?", "bound").reason, "several_stations")
        self.assertEqual(offer("Millennium cost?", "bound").routes, ())
        self.assertEqual(offer("Next train at mILL? Mill!", "bound").routes,
                         ("NEXT MILL", "FARE MILL"))
        self.assertEqual(offer("To Hill", "bound").reason, "unclear_task")
        self.assertIsNone(rules_only("How much time until a train leaves Hill?"))
        self.assertEqual(rules_only("What is the fare at Pier?"), "FARE PIER")
        # Retain the limitation rather than tuning a cue list on the test questions.
        self.assertEqual(offer("How much does parking cost at Pier?", "bound").reason, "one_station")

    def test_decoder_handles_shared_prefixes_and_end_of_sequence(self):
        class Tokenizer:
            eos_token_id = 0

            def encode(self, text, add_special_tokens):
                return [ord(c) for c in text]
        tree = token_menu(Tokenizer(), ["A", "AB", "AC", "D"])
        self.assertEqual(tree[()], [65, 68])
        self.assertEqual(tree[(65,)], [0, 66, 67])
        self.assertEqual(tree[(65, 67)], [0])
        for invalid in ([], [""], ["1234567890"]):
            with self.assertRaises(ValueError):
                token_menu(Tokenizer(), invalid)

    def test_short_circuit_still_has_one_root(self):
        sink = configure(routing=True)
        t = QUESTIONS["unknown-N01"]
        row = request(None, t.case, "bound", "unit", trial=t)
        sdk.flush()
        self.assertEqual(validate(sink.spans, [row]), {"invoke_agent": 1})
        self.assertEqual(row["outcome"], "withheld")
        self.assertEqual(row["tokens"], 0)
        self.assertIsNone(receipt(row, sink.spans)["reply"])
        self.assertIs(sink.spans[0]["attributes"]["nightline.called"]["value"], False)

    def test_station_check_is_enforced_at_dispatch(self):
        sink = configure(routing=True)
        with self.assertRaises(ValueError):
            request(Stub("FARE HILL"), QUESTIONS["pilot-F01-pier"].case, "bound", "unit")
        sdk.flush()
        self.assertFalse(any(s["attributes"]["gen_ai.operation.name"]["value"] == "execute_tool"
                             for s in sink.spans))

    def test_bad_free_reply_stays_visible(self):
        sink = configure(routing=True)
        t = QUESTIONS["pilot-F01-pier"]
        row = request(Stub("PIER"), t.case, "free", "unit", trial=t)
        sdk.flush()
        self.assertEqual(validate(sink.spans, [row]), {"invoke_agent": 1, "chat": 1})
        self.assertEqual(row["outcome"], "unanswered")
        self.assertEqual(receipt(row, sink.spans)["reply"], "PIER")
        changed = {**row, "outcome": "correct"}
        with self.assertRaises(ValueError):
            receipt(changed, sink.spans)

    def test_kiosk_review_changes_or_cancels_the_action(self):
        sink = configure(routing=True)
        model = Stub("FARE PIER")
        parking = QUESTIONS["limit-04-pier"].case
        cancelled = request(model, parking, "bound", "unit", review=lambda _: None)
        corrected = request(model, QUESTIONS["fresh-N08-pier"].case, "bound", "unit",
                            review=lambda _: "NEXT PIER")
        selected = request(None, QUESTIONS["unknown-N01"].case, "bound", "unit",
                           review=lambda _: "FARE MILL")
        sdk.flush()
        self.assertEqual(validate(sink.spans, [cancelled, corrected, selected]),
                         {"invoke_agent": 3, "chat": 2, "execute_tool": 2})
        self.assertEqual(cancelled["choice"], "ASK")
        self.assertIsNone(cancelled["action"])
        self.assertEqual(corrected["choice"], "MOSS")
        self.assertEqual(selected["choice"], "240 cents")
        self.assertTrue(all("nightline.expected" not in s["attributes"] for s in sink.spans))
        with self.assertRaises(ValueError):
            request(model, parking, "bound", "unit", review=lambda _: "REFUND PIER")
        with self.assertRaises(ValueError):
            request(model, parking, "bound", "unit", review=lambda _: None, trial=QUESTIONS["limit-04-pier"])

    def test_review_never_defaults_to_the_suggestion(self):
        for n, route in enumerate(ROUTES, 1):
            answers = iter(["unrecognized", str(n)])
            self.assertEqual(confirm("FARE PIER", lambda _: next(answers), lambda _: None), route)
        self.assertIsNone(confirm("FARE PIER", lambda _: "", lambda _: None))


class Stub:
    """Only tests the wrapper. All public receipts come from local Qwen inference."""
    def __init__(self, reply):
        self.reply = reply

    def chat(self, system, messages, **kwargs):
        return dict(text=self.reply, input=11, output=3, finish="stop")


class PublishedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(RECORDING.read_text())

    def test_recording_and_hashes(self):
        for name, expected in HASHES.items():
            self.assertEqual(hashlib.sha256((DOCS / name).read_bytes()).hexdigest(), expected)
        self.assertEqual(audit(self.data), {"invoke_agent": 648, "chat": 570, "execute_tool": 469,
                                             "NEXT": 233, "FARE": 236, "tokens": 56138})
        self.assertEqual(len({t.case.question for t in QUESTIONS.values()}), 216)

    def test_reject_corrupted_receipts(self):
        for field, invalid in (("outcome", "wrong"), ("choice", "LARK"), ("spans", {}),
                               ("reply", None), ("unexpected", "value")):
            data = deepcopy(self.data)
            data["records"][0]["turns"]["free"][field] = invalid
            with self.assertRaises(ValueError):
                audit(data)

    def test_sentry_grouping_and_unanswered_token_total(self):
        records = self.data["records"]
        grouped = Counter(("execute_tool" in r["spans"], r["outcome"])
                          for q in records for r in q["turns"].values())
        self.assertEqual(grouped, {(True, "correct"): 368, (True, "wrong"): 12,
                                   (True, "false_call"): 89, (False, "withheld"): 127,
                                   (False, "unanswered"): 52})
        rows = [r for _, r in unanswered_pilot(records)]
        self.assertEqual(len(rows), 14)
        self.assertEqual(sum(r["input"] for r in rows), 1303)
        self.assertEqual(sum(r["output"] for r in rows), 46)
        self.assertTrue(all(set(r["spans"]) == {"invoke_agent", "chat"} for r in rows))

    def test_exploratory_run_matches_frozen_menu(self):
        examples = json.loads((DOCS / "examples.json").read_text())
        self.assertEqual(tuple(examples), (*NAMES, *CONTROLS))
        base = {r["key"]: r["turns"]["menu"]["action"] for r in self.data["records"]
                if r["split"] in ("unknown", "absent")}
        self.assertEqual(examples["Park"], base)
        self.assertEqual(examples["reverse menu"], base)
        self.assertEqual(len(base), 36)
        for routes in examples.values():
            self.assertEqual(set(routes), set(base))
            self.assertTrue(set(routes.values()).issubset(ROUTES))
        self.assertEqual(Counter(r.split()[1] for r in examples["Harbor"].values()),
                         {"HILL": 29, "PIER": 7})

    def test_station_probe_keeps_the_recorded_verb_and_decision(self):
        probe = json.loads(STORED.read_text())
        variants = json.loads((DOCS / "examples.json").read_text())
        records = self.data["records"]
        verify_scores(probe, records, variants)
        full = probe["Park"]
        self.assertEqual(full["unknown-N01"]["top_piece"], " QU")
        self.assertEqual(full["unknown-N06"]["full_choice"], "HILL")
        self.assertEqual(full["fresh-N03-hill"]["top_piece"], " Hill")
        self.assertTrue(all(full[key]["forced"] for key in variants["Park"]))
        self.assertEqual(Counter(full[key]["full_choice"] for key in variants["Park"]),
                         {"PIER": 18, "HILL": 12, "MILL": 6})
        valid = [q for q in records if q["target"]]
        self.assertEqual(len(valid), 144)
        self.assertTrue(all(full[q["key"]]["original"] == full[q["key"]]["full_choice"]
                            for q in valid))
        blocked = [q for q in valid if full[q["key"]]["forced"]]
        self.assertEqual(len(blocked), 4)
        self.assertEqual(sum(q["turns"]["menu"]["outcome"] == "correct" for q in blocked), 3)
        for split, count in [("either", 21), ("limit", 11)]:
            self.assertEqual(sum(not full[q["key"]]["forced"] for q in records
                                 if q["split"] == split), count)

    def test_cross_model_replay_covers_the_same_questions(self):
        expected = {
            QWEN: ([44, 67, 55], {"PIER": 36}, 8),
            "SmolLM2-135M-Instruct-8bit": ([7, 48, 43], {"MILL": 26, "HILL": 8, "PIER": 2}, 0),
            "SmolLM2-360M-Instruct-6bit": ([32, 38, 35], {"MILL": 12, "HILL": 24}, 2),
        }
        self.assertEqual(set(expected), set(MODELS))
        for name, (correct, guesses, bad) in expected.items():
            with self.subTest(model=name):
                data = original() if name == QWEN else json.loads(
                    (DOCS.parent / "evidence" / (name + ".json")).read_text())
                self.assertEqual(data["model"], name)
                counts, stops = evaluate(data)
                self.assertEqual(stops, guesses)
                self.assertEqual([counts[p]["fresh"]["correct"] for p in ("free", "menu", "bound")],
                                 correct)
                self.assertEqual(counts["free"]["stops"]["false_call"], bad)
                self.assertEqual(counts["menu"]["stops"]["false_call"], 60)
                self.assertEqual(counts["bound"]["stops"]["withheld"], 60)
                self.assertEqual(counts["bound"]["fresh"]["unanswered"], 12)
                self.assertEqual(counts["bound"]["limits"]["false_call"], 6)


class ScheduleTest(unittest.TestCase):
    def test_service_second_and_six_hour_boundary(self):
        self.assertEqual(service_seconds("24:04:01"), 86400 + 241)
        with self.assertRaises(ValueError):
            service_seconds("48:00:00")
        key = ("M1", "0", "sample")
        ref, buckets = indexes([(key, date(2026, 12, 14), "24:04:00"),
                                (key, date(2026, 12, 15), "05:00:00")])
        self.assertEqual(first(ref[key], 0), 240)
        self.assertEqual(by_service_day(buckets[key], ["2026-12-15"], 0), 18000)
        self.assertEqual(first([21600], 0), 21600)
        self.assertIsNone(first([21601], 0))

    def test_minute_totals_reconcile(self):
        data = json.loads((DOCS / "lille.json").read_text())
        self.assertEqual(sum(r["total"] for r in data["totals"].values()), 151200)
        for h, slots in data["minutes"].items():
            self.assertEqual(len(slots), 60)
            self.assertEqual({r["total"] for r in slots}, {840})
            for k in ("right", "later", "missing", "empty"):
                self.assertEqual(sum(r[k] for r in slots), data["totals"][h][k])


if __name__ == "__main__":
    unittest.main()
