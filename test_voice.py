"""Fictional turns only. The public corpus stays off CI and out of telemetry."""
import unittest

from voice import dispatch, events, normalize, summarize

OK, WRONG, NOISE = "understandable_correct", "understandable_incorrect", "nonunderstandable"


class Listening(unittest.TestCase):
    def test_gaps_and_call_boundaries_reset_the_bit(self):
        adjacent = [(0, "yes", OK, "yes"), (1, "now", WRONG, "no")]
        gap = [(0, "yes", OK, "yes"), (2, "now", OK, "now")]
        self.assertEqual(list(events(adjacent))[-1]["response"]["context"], "NOW")
        self.assertEqual(list(events(gap))[-1]["response"]["context"], "CONFIRM")
        local = summarize([[(0, "yes", OK, "yes")], [(0, "now", OK, "now")]])
        self.assertEqual(local["arms"]["context"]["prompt"], 1)

    def test_decision_never_sees_transcript(self):
        for ref in ("yes", "no", "now", "tomorrow", "next bus"):
            out = list(events([(1, "yes", WRONG, "no"), (2, "now", WRONG, ref)]))
            self.assertEqual(out[1]["response"]["context"], "NOW")
        self.assertEqual(dispatch(normalize("  NOW  "), False, "context"), "CONFIRM")
        self.assertEqual(dispatch("no", True, "context"), "NONE")
        self.assertEqual(dispatch("now 12", True, "context"), "NONE")

    def test_precision_cost_and_missing_turns(self):
        calls = [[(0, "now", WRONG, "no"), (1, "right now", OK, "right now"),
                  (2, "yes", OK, "yes"), (3, "now", NOISE, "noise")],
                 [(0, "now", OK, "now"), (1, "next bus", OK, "the next bus"),
                  (2, "yes", WRONG, "previous bus")]]
        result = summarize(calls)
        self.assertEqual(result["population"]["turns"], 7)
        self.assertEqual(result["population"]["reference_commands"], 4)
        self.assertEqual(result["arms"]["direct"]["no_as_now"], 1)
        self.assertEqual(result["arms"]["context"]["unknown_as_now"], 1)
        self.assertEqual(result["arms"]["context"]["correct_deferred"], 1)
        self.assertEqual(result["arms"]["confirm_now"]["match"], 2)
        self.assertEqual(result["arms"]["context"]["prompt"], 2)
        self.assertEqual(result["bare_now"]["calls"], 2)


if __name__ == "__main__":
    unittest.main()
