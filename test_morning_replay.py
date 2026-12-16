"""Offline checks for the morning replay and Sentry groupings."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from audit_delivery import compare_morning_roots
from audit_rail import MORNING, collect
from morning_export import MODEL, contrast, miss_list


class MorningReplay(unittest.TestCase):
    def test_swap_counts_follow_trains(self):
        def pair(labels, a, b, observed=True):
            loss = [a - min(a, b), b - min(a, b)] if observed else None
            return dict(models={MODEL: dict(labels=labels)}, score=dict(loss=loss),
                        facts=[dict(reached=a), dict(reached=b)])

        rows = [pair("BABA", 30, 10), pair("AABB", 20, 25), pair("ABAB", 40, 30),
                pair("AAAA", 15, 15), pair("AAAA", 15, 20, False)]
        self.assertEqual(contrast(rows), dict(n=5, by_view=[3, 3, 3, 3], all_four=2,
                                              same_letter=4, lost=1, gained=1, unresolved=1, ties=1))

    def test_refresh_requires_two_timely_and_confirmed_records(self):
        items, _ = collect(["m2"])
        row, = [r for r in items if r["key"] == "m2-031"]
        key = row["key"]
        ids = ["m2/" + r["id"] for r in row["rides"]]
        at = min(r["dep"] for r in row["rides"]) - 60
        state = dict(at=at, unknown=False, left=None, reached=None, eta=None)
        history = dict(checks={i: dict(status="matched") for i in ids},
                       snapshots={key: dict(at=at, states=[state, dict(state)])})

        def error(h):
            result, = miss_list([row], h)
            self.assertEqual((result["penalty"], result["effect"]), (132, "hurt"))
            return result["refresh"]

        self.assertEqual(error(history), [None, None])
        for field, value in (("at", at + 1), ("unknown", True), ("left", at), ("reached", at), ("eta", False)):
            changed = deepcopy(history)
            changed["snapshots"][key]["states"][1][field] = value
            self.assertIsNone(error(changed))
        history["checks"][ids[0]]["status"] = "later"
        self.assertIsNone(error(history))
        self.assertEqual(miss_list([row], history)[0]["archived"], ["later", "matched"])

    @patch("audit_delivery.read")
    def test_equal_total_cannot_hide_a_different_reply_distribution(self, read):
        read.return_value = {"runs": [dict(model=MODEL, labels="BAAA"), dict(model=MODEL, labels="BABA")]}
        http = {w + "-forecast": {"last": "2026-12-16T05:51:20Z"} for w in MORNING}
        observation = dict(checkpoint=MODEL, asOf="2026-12-16T05:52:00Z", models={MODEL: 12},
                           replies={"BAAA": 6, "BABA": 6}, sameLetter=6)
        compare_morning_roots(observation, http, MORNING)
        for change in [dict(replies={"BAAA": 5, "BABA": 7}), dict(sameLetter=7),
                       dict(models={MODEL: 11}), dict(asOf="2026-12-16T05:51:19Z")]:
            with self.assertRaises(AssertionError):
                compare_morning_roots({**observation, **change}, http, MORNING)


if __name__ == "__main__":
    unittest.main()
