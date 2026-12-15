"""The model must name the train. No departure or ordered menu can do it for it."""
from unittest import TestCase
from answer_policy import ARMS, prompt, resolve, scores


class TestArrivalInterface(TestCase):
    def setUp(self):
        self.offers = [dict(leave="08:30:10", arrive="09:13:44"),
                       dict(leave="08:35:23", arrive="09:10:55")]

    def test_all_four_displays(self):
        for arm in ARMS:
            for v in range(4):
                _, text, offered = prompt(arm, self.offers, v)
                self.assertNotIn("08:3", text)
                self.assertNotIn("first train", text)
                rows = text.splitlines()[:2]
                if arm != "letter":
                    self.assertEqual(offered[v & 1], "09:13:44")
                for i, ride in enumerate(self.offers):
                    row = i ^ (v & 1)
                    letter = "AB"[i ^ (v >> 1)]
                    self.assertEqual(rows[row], f"{letter} arrives at {ride['arrive']}.")
                    value = offered[row]
                    if arm == "free":
                        value = f"I'd pick **{value}**."
                    self.assertEqual(resolve(arm, self.offers, v, value, "stop", None if arm == "free" else 1), i)

    def test_same_instructions_for_masked_and_free_time(self):
        for v in range(4):
            self.assertEqual(prompt("time", self.offers, v), prompt("free", self.offers, v))

    def test_never_resolve_an_unknown_time_or_choose_the_earlier_of_two_replies(self):
        for s in ("09:10", "09:10:54", "091055", "09:10:55 or 09:13:44",
                  "09:10:55. Again 09:10:55", "109:10:55", "09:10:550", "A", ""):
            self.assertIsNone(resolve("free", self.offers, 0, s, "stop", None))
        self.assertIsNone(resolve("free", self.offers, 2, "09:10:55", "length", None))

    def test_ties_earn_no_shortcut(self):
        self.assertIsNone(resolve("time", self.offers, 0, "09:10:55", "stop", 0))
        self.assertIsNone(resolve("letter", self.offers, 0, "A", "stop", 0))
        tied = [self.offers[1]] * 2
        for arm in ("time", "free"):
            self.assertIsNone(resolve(arm, tied, 0, "09:10:55", "stop", None))
        self.assertEqual(resolve("letter", tied, 0, "A", "stop", 1), 0)

    def test_no_hindsight(self):
        for v in range(4):
            self.assertEqual(resolve("time", self.offers, v, "09:13:44", "stop", 1), 0)
        self.assertTrue(scores([0, 0, 0, 0], [0, 55])["all_four"])
        self.assertFalse(scores([0, 0, 0, 0], [55, 0])["normal"])
        self.assertEqual(scores([0, None, 0, 1], [0, 0]),
                         dict(normal=True, all_four=False, correct=3, consistent=False, invalid=1))
        self.assertEqual(scores([0, 0, 0, 0], None)["correct"], 0)

    def test_invalid_views(self):
        for x in (-1, 4):
            with self.assertRaises(ValueError):
                prompt("letter", self.offers, x)
        with self.assertRaises(ValueError):
            prompt("suggested", self.offers, 0)
