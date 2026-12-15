"""Paired intent checks. No external services, weights, or network."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from answer_policy import prompt
from audit_evening import check_run, reverse, summary
from evening_policy import TASKS, offer, readout, responds, sequence, tag
from rail_board import write
from rail_policy import timetable
from test_rail import BASE, offer as project, train


RIDES = [project(train(1, a=1500)), project(train(2, d=120, a=1350))]
TABLE = timetable(RIDES, BASE)


def fake(table, earlier=1.0, later=-1.0):
    replies = {}
    for task, v in sequence(0):
        choices = offer(task, table, v)[-1]
        margin = None
        text = "AB"[v >> 1 ^ (v & 1)]
        if task != "original":
            value = earlier if task == "earlier" else later
            margin = (1 if v & 1 else -1) * value if choices[0] != choices[1] else None
            text = choices[int(bool(margin) and margin < 0)]
        replies[tag(task, v)] = dict(text=text, margin=margin, finish="stop", usage=[53, 2])
    return replies


class Evening(unittest.TestCase):
    def test_only_direction_word_changes(self):
        for v in range(4):
            a, b = offer("earlier", TABLE, v), offer("later", TABLE, v)
            self.assertEqual(a, prompt("time", TABLE, v))
            self.assertEqual(a[:2], tuple(line.replace("later", "earlier") for line in b[:2]))
            self.assertEqual(a[2], b[2])
        for i in range(12):
            self.assertEqual(set(sequence(i)), {(t, v) for t in TASKS for v in range(4)})

    def test_opposite_answers_and_row_aliases(self):
        picks = readout(TABLE, fake(TABLE))
        self.assertEqual(picks["original"], [0, 1, 0, 1])
        self.assertEqual(picks["earlier"], [1]*4)
        self.assertEqual(picks["later"], [0]*4)
        self.assertEqual(responds(picks), [True]*4)
        self.assertEqual(picks["contrast"], [1]*4)
        self.assertEqual(reverse([150, 0]), [0, 150])
        self.assertEqual(reverse([0, 0]), [0, 0])
        self.assertIsNone(reverse(None))

    def test_no_hidden_minimum(self):
        # A deliberate wrong preference must survive, even when smaller digits are obvious.
        p = readout(TABLE, fake(TABLE, -1.5, 1.0))
        self.assertEqual(p["earlier"], [0]*4)
        self.assertEqual(p["contrast"], [0]*4)
        p = readout(TABLE, fake(TABLE, -1.5, -2.0))
        self.assertEqual(p["earlier"], p["later"])
        self.assertEqual(p["contrast"], [1]*4)
        self.assertFalse(any(responds(p)))

    def test_tied_scores_times_and_unfinished_calls(self):
        table = [TABLE[0], TABLE[0]]
        self.assertEqual(readout(table, fake(table))["earlier"], [None]*4)
        self.assertEqual(readout(TABLE, fake(TABLE, 1, 1))["contrast"], [None]*4)
        self.assertEqual(readout(TABLE, fake(TABLE, 0, 1))["contrast"], [None]*4)
        r = fake(TABLE)
        r["later.board"]["finish"] = "length"
        self.assertEqual(readout(TABLE, r)["contrast"], [None, 1, 1, 1])

    def test_local_sdk_round_trip(self):
        import evening_agent
        from rail_board import utc
        board = dict(wave="fixture", start=utc(BASE), offers=RIDES,
                     races=[dict(id="fixture-001", left=RIDES[0]["id"], right=RIDES[1]["id"])])
        replies = fake(TABLE)

        class Model:
            def chat(self, system, messages, allowed):
                v = next(v for v in range(4) if offer("original", TABLE, v)[1] == messages[0]["content"])
                return {"input": 53, "output": 2, "text": replies[tag("original", v)]["text"], "finish": "stop"}

        def generate(model, arm, system, user, offered):
            t = "earlier" if "earlier" in system else "later"
            v = next(v for v in range(4) if offer(t, TABLE, v)[1] == user)
            return replies[tag(t, v)]

        with TemporaryDirectory() as tmp, patch.object(evening_agent, "load", return_value=Model()), \
                patch.object(evening_agent, "generate", side_effect=generate):
            path = Path(tmp) / "board.json"
            write(path, board)
            data, memory = evening_agent.run(path, tmp)
        self.assertEqual(len(memory.spans), 15)
        row = data["runs"][0]
        check_run(row, TABLE, 0)
        bad = deepcopy(row)
        bad["picks"]["later"][0] = 1
        with self.assertRaises(AssertionError):
            check_run(bad, TABLE, 0)
        win = summary([(RIDES, row, dict(status="observed", loss=[250, 0]))])
        self.assertEqual(win["totals"]["both_directions"], 1)
        late = summary([(RIDES, row, dict(status="late_seal", loss=None))])
        self.assertEqual(late["totals"]["both_directions"], 0)
        self.assertEqual(late["strategies"]["earlier"]["posted_all_four"], 1)
        self.assertEqual(late["strategies"]["clock"]["normal"], 0)
