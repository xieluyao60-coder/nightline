import unittest

from audit_twins import bounds, compare


class SameBoardTests(unittest.TestCase):
    def test_tied_arrivals_lose_nothing(self):
        rows = [dict(prompts="identical", key=i, loss=loss, service="M")
                for i, loss in enumerate(([0, 0], [19, 0], [0, 4], [0, 3]))]
        r = bounds(rows, True)
        self.assertEqual(r["conflicts"], 1)
        self.assertEqual(r["minimum_misses"], 1)
        self.assertEqual(r["minimum_excess_seconds"], 7)

    def test_route_is_optional_extra_information(self):
        rows = [dict(prompts="identical", key=i, loss=loss, service=i)
                for i, loss in enumerate(([0, 7], [5, 0]))]
        self.assertEqual(bounds(rows, True)["conflicts"], 0)
        self.assertEqual(bounds(rows, False)["minimum_misses"], 1)
        self.assertEqual(bounds(rows, False)["minimum_excess_seconds"], 5)

    def test_different_prompts(self):
        rows = [dict(prompts=i, key=i, loss=loss, service="M")
                for i, loss in enumerate(([0, 7], [5, 0]))]
        self.assertEqual(bounds(rows, True)["conflicts"], 0)

    def test_exact_train_comparison(self):
        data = compare(waves=["w1"], evening=["e1"])
        self.assertEqual(data["eligible"], 176)
        a, b = data["example"]
        self.assertEqual(a["labels"], "ABBA")
        self.assertEqual(a["labels"], b["labels"])
        self.assertEqual(a["loss"], [314, 0])
        self.assertEqual(b["loss"], [0, 774])
        self.assertEqual(a["due"][0]-a["due"][1], 150)
        self.assertEqual(b["left"][1]-b["scheduled"][1], 771)
        self.assertEqual(b["scheduled"][0]-a["scheduled"][0], 5*3600)
        self.assertEqual(a["digest"], b["digest"])
        self.assertIn([a["key"], b["key"]], data["same_route"]["examples"])
