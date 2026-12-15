"""Regression cases for a ring line, the four presentations and delayed scoring."""
from copy import deepcopy
from itertools import product
import unittest

from rail_board import epoch, legs, pair, project, utc
from rail_policy import decode, decide, display, pattern, rules, timetable
from rail_score import outcome, settle, summarize_run

BASE = epoch("2026-12-15T12:00:00Z")


def call(station, kind, offset):
    return dict(stationShortCode=station, type=kind, cancelled=False,
                trainStopping=True, commercialStop=True, scheduledTime=utc(BASE + offset))


def train(number, stop="TKL", d=0, a=1200):
    return dict(trainNumber=number, trainCategory="Commuter", commuterLineID="K",
                cancelled=False, departureDate="2026-12-15", version=7, timeTableRows=[
                    call("HKI", "DEPARTURE", d), call(stop, "ARRIVAL", a)])


def offer(t):
    return next(project(t, "HKI", "TKL", BASE, {}))


class Boarding(unittest.TestCase):
    def test_look_forward_in_the_loop(self):
        t = train(1)
        t["timeTableRows"] = [
            call("HKI", "DEPARTURE", 0), call("PSL", "ARRIVAL", 91),
            call("PSL", "DEPARTURE", 110), call("LEN", "ARRIVAL", 1310),
            call("LEN", "DEPARTURE", 1350), call("PSL", "ARRIVAL", 2700),
            call("PSL", "DEPARTURE", 2760), call("HKI", "ARRIVAL", 2880)]
        self.assertEqual([(i, j) for i, j, *_ in legs(t, "LEN", "PSL")], [(4, 5)])
        self.assertEqual([(i, j) for i, j, *_ in legs(t, "PSL", "HKI")], [(6, 7)])
        self.assertEqual(list(legs(t, "LEN", "TKL")), [])
        t["timeTableRows"][5]["commercialStop"] = False
        self.assertEqual(list(legs(t, "LEN", "PSL")), [])

    def test_long_way_and_no_hindsight(self):
        t = train(1)
        t["timeTableRows"].insert(1, call("LEN", "ARRIVAL", 150))
        self.assertEqual(list(legs(t, "HKI", "TKL")), [])
        for k in ("cancelled", "actualTime", "unknownDelay"):
            t = train(1)
            t["timeTableRows"][1][k] = utc(BASE + 867) if k == "actualTime" else True
            reasons = {"cancelled": 0, "already_observed": 0, "unknown_delay": 0}
            self.assertEqual(list(project(t, "HKI", "TKL", BASE, reasons)), [])
            self.assertEqual(sum(reasons.values()), 1)
        t = train(1)
        t["timeTableRows"].insert(0, call("PSL", "ARRIVAL", -120))
        t["timeTableRows"][0]["actualTime"] = utc(BASE - 121)
        self.assertNotIn("actualTime", str(offer(t)))

    def test_not_every_advertised_time_is_an_observation(self):
        t = train(3)
        t["timeTableRows"][1]["liveEstimateTime"] = utc(BASE + 1251)
        self.assertEqual(offer(t)["eta"], BASE + 1251)
        self.assertEqual(outcome(offer(t), t)["status"], "missing")
        for field, value, status in [("scheduledTime", utc(BASE + 1), "changed"),
                                     ("stationShortCode", "LEN", "changed"),
                                     ("cancelled", True, "cancelled")]:
            changed = deepcopy(t)
            changed["timeTableRows"][1][field] = value
            self.assertEqual(outcome(offer(t), changed)["status"], status)

    def test_posted_legs_once(self):
        offers = [offer(train(n, d=d, a=3000)) for n, d in [(2, 0), (1, 0), (3, 900),
                                                             (4, 1800), (5, 1900)]]
        races = pair(offers, BASE, "test")
        self.assertEqual(len(races), 3)
        self.assertEqual(races[0]["left"], offers[1]["id"])
        self.assertEqual(races[-1]["right"], offers[3]["id"])
        self.assertFalse(pair([offers[0], offers[3]], BASE, "test"))
        self.assertFalse(pair([offers[-2], offers[-1]], BASE, "test"))


class Decision(unittest.TestCase):
    def setUp(self):
        self.rides = [offer(train(1, d=60, a=900)), offer(train(2, d=240, a=1080))]
        self.rides[0]["eta"] = BASE + 1125
        self.table = timetable(self.rides, BASE)

    def test_spread_and_equality(self):
        self.assertEqual(self.table[0], dict(leave="08:31:00", arrive="08:48:45"))
        self.assertEqual(rules(self.rides), dict(first=0, departure=0, schedule=0, clock=1))
        self.assertEqual(decide(self.table, "AABB")["stable_only"], 0)
        self.assertEqual(decide(self.table, "ABBA")["stable_only"], 1)
        self.assertEqual(decide(self.table, "ABBA")["choice"], 1)
        self.rides[1]["eta"] = self.rides[0]["eta"]
        self.assertEqual(rules(self.rides)["clock"], 0)

    def test_all_presentations_and_outputs(self):
        for answers in product("AB", repeat=4):
            labels = "".join(answers)
            picks = decode(labels)
            for i, label in enumerate(answers):
                rows = display(self.table, i)
                pick = next(r for r in rows if r["label"] == label)
                self.assertEqual(pick["leave"], self.table[picks[i]]["leave"])
            self.assertEqual(pattern(labels) == "train", len(set(picks)) == 1)
        for seq, kind in [("ABBA", "row"), ("BAAB", "row"), ("AAAA", "letter"),
                          ("BBBB", "letter"), ("AABB", "train"), ("ABAB", "mixed")]:
            self.assertEqual(pattern(seq), kind)
        with self.assertRaises(ValueError):
            decode("AAAC")

    def test_late_label_can_reverse_a_decision(self):
        facts = {r["id"]: dict(status="observed", left=r["dep"], reached=r["arr"]) for r in self.rides}
        result = settle(self.rides, facts, BASE - 60)
        self.assertEqual(result["loss"], [0, 180])
        row = dict(labels="ABBA", **decide(self.table, "ABBA"))
        self.assertEqual(summarize_run(row, result)["effect"], "hurt")
        self.assertEqual(settle(self.rides, facts, BASE + 60)["status"], "late_seal")
        facts[self.rides[1]["id"]]["reached"] -= 180
        tied = summarize_run(row, settle(self.rides, facts, BASE - 60))
        self.assertEqual((tied["effect"], tied["all_four"]), ("tie", True))
        facts[self.rides[1]["id"]]["status"] = "cancelled"
        loss = settle(self.rides, facts, BASE - 60)
        self.assertIsNone(loss["loss"])
        self.assertEqual(summarize_run(row, loss)["effect"], "unresolved")


if __name__ == "__main__":
    unittest.main()
