"""Lock all receipts, regression scores, rejection reasons and edits to the published banks."""
from hashlib import sha256
import json
from unittest import TestCase

import audit_index
import audit_retest as test_b
import counter
import counter_check as test_c
from review_writer import browser_bank, report
from signal_bank import cases as first
from retest_bank import cases as second
from signal_dev import training


class CounterCheck(TestCase):
    def test_fixed_documents(self):
        for file, digest in (
            (test_b.FILE, "7913bbe2a90bf0daa4d6b7854a98832b24bc2cb981a55fc9eb887796ee8b91d1"),
            (test_b.VECTORS, "731442481897616f3509e3cd2f21f248feed85c910b5b289ba4ef4cc7e1716a0"),
            (test_c.EVIDENCE / "runs.json", "a71e4b0362e4817eac85777125cb56b880596244e25841d7851a9f385733873f"),
            (test_c.EVIDENCE / "vectors.json", "b86829f639afe134dfca60aef1ffd73ebc44150db49c263fbde23abbca4fb7c8"),
        ):
            self.assertEqual(sha256(file.read_bytes()).hexdigest(), digest)

    def test_three_way_comparison(self):
        data, vectors = [json.loads(p.read_text()) for p in (test_b.FILE, test_b.VECTORS)]
        ledger = test_b.audit(data, vectors)
        self.assertEqual(ledger, dict(invoke_agent=3888, chat=2061, execute_tool=2061, tokens=208224,
                                      shared_calls=621, shared_readouts=567, FARE=1035, NEXT=1026))
        results = test_b.compare(data)
        self.assertEqual([results["totals"][k]["pairs"] for k in (*test_b.ARMS, "raw", "probe", "text")],
                         [260, 540, 585, 473, 572, 585])
        self.assertTrue(all(v["signal_v2"]["pairs"] == 65 for v in results["by_model"].values()))
        self.assertEqual(results["transitions"]["signal"], dict(kept=531, failed=54, gained=54, lost=9))

    def test_evidence_cannot_be_relabelled(self):
        data, vectors = [json.loads(p.read_text()) for p in (test_b.FILE, test_b.VECTORS)]
        sample = data["records"][0]["runs"][data["models"][0]]["signal_v2"]
        sample["action"] = "NEXT FAKE"
        with self.assertRaises(ValueError):
            test_b.audit(data, vectors)
        sample["action"] = sample["reply"]
        vectors[sample["trace"]].pop()
        with self.assertRaises(ValueError):
            test_b.audit(data, vectors)

    def test_index_transcription(self):
        data = json.loads(test_b.FILE.read_text())
        self.assertEqual(audit_index.verify("retest", data)[1], 8010)
        record = data["records"][0]["runs"][data["models"][0]]["signal_v2"]
        record["reply"] = "NEXT HILL"
        with self.assertRaises(ValueError):
            audit_index.verify("retest", data)

    def test_local_comparison(self):
        results = test_c.audit(test_c.EVIDENCE, test_c.cases())
        self.assertEqual(results["ledger"], dict(invoke_agent=2592, chat=1557, execute_tool=1557,
                                                tokens=157150, both_called=594))
        self.assertEqual([results["totals"][k]["pairs"] for k in ("scope", "signal", "raw", "probe", "text")],
                         [246, 639, 550, 635, 639])
        self.assertTrue(all(v["signal"]["pairs"] == 71 for v in results["by_model"].values()))

    def test_writer_and_review(self):
        stats = report()
        self.assertEqual((sum(stats["filters"].values()), stats["filters"]["accepted"]), (435, 72))
        self.assertEqual((stats["changed_pairs"], stats["changed_supported"]), (24, 17))
        self.assertEqual((stats["unmodified"]["pairs"], stats["unmodified"]["possible"]), (48, 48))
        self.assertEqual(stats["draft_with_intended_labels"]["pairs"], 60)
        self.assertEqual(stats["reviewed"]["errors"], ["context-04a"])
        self.assertEqual(stats["reviewed"]["withheld"], 72)

    def test_browser_bank_comes_from_the_frozen_questions(self):
        bank = json.loads((counter.ASSET.parent / "test-c.json").read_text())
        self.assertEqual(browser_bank(), bank)
        self.assertEqual(sum("draft" in row for row in bank), 24)
        for row in bank:
            self.assertLessEqual(set(row), {"key", "questions", "when", "answer", "action", "draft", "reason"})
            self.assertTrue(all(len(q) <= 300 for q in row["questions"] + row.get("draft", [])))

    def test_export_and_regressions(self):
        self.assertEqual(counter.export(), json.loads(counter.ASSET.read_text()))
        for bank in (first(), second()):
            self.assertEqual(test_c.summarize(test_c.portable(bank))["pairs"], 72)
        for q, station, verb in training():
            self.assertEqual(counter.decide(q), f"{verb} {station}", q)
        self.assertEqual(counter.ask("Single fare at Hill?", "2026-12-31 23:59")["choice"], "310 cents")
        self.assertIsNone(counter.decide("How much is a theatre ticket at Pier?"))
