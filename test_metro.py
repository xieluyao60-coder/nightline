import json
from datetime import datetime
from pathlib import Path
import shutil
import subprocess
from unittest import TestCase

import sentry_sdk as sdk

from metro_agent import DEFAULT_MODEL, ask, network, query, stop_name
from tracing import configure, validate

ROOT = Path(__file__).parent
NOW = datetime(2026, 12, 15)
FOUR = "4 Cantons Stade Pierre Mauroy"


class FakeModel:
    def __init__(self, text):
        self.text = text

    def chat(self, system, dialog, *, allowed):
        assert self.text and self.text in allowed
        return dict(text=self.text, input=107, output=2, finish="stop")


class MetroTest(TestCase):
    def test_early_departure_belongs_to_previous_service(self):
        stop = stop_name("4 cantons stade pierre mauroy")
        self.assertEqual(stop, FOUR)
        result = query("NEXT", stop, NOW)
        self.assertEqual(result["departures"], [
            {"line": "M1", "stop": "4CA099", "destination": "Lille Chu - Eurasanté",
             "departure": "2026-12-15 00:04:00", "service_date": "2026-12-14",
             "service_clock": "24:04:00"}])
        self.assertEqual(query("FARE", stop, NOW), {"product": "TRAJET UNITAIRE", "price": "1.90 EUR"})

    def test_each_direction_and_boundaries(self):
        self.assertEqual(len(network()["platforms"]), 120)
        self.assertEqual(stop_name("Republique Beaux arts"), "République Beaux-Arts")
        self.assertEqual(len(query("NEXT", "Gare Lille Flandres", NOW)["departures"]), 4)
        for n in ("Pier", "Rihour Heights", "", "Gare"):
            with self.assertRaises(ValueError):
                stop_name(n)
        with self.assertRaises(ValueError):
            query("OTHER", FOUR, NOW)

    def test_real_station_mode_sends_no_telemetry(self):
        sink = configure(False)
        rows = [
            ask(FakeModel("NEXT"), DEFAULT_MODEL, FOUR, NOW, "When is the next train?"),
            ask(FakeModel("FARE"), DEFAULT_MODEL, FOUR, NOW, "How much is a ticket?"),
            ask(FakeModel(None), DEFAULT_MODEL, FOUR, NOW, "How much does parking cost?"),
            ask(FakeModel("ASK"), DEFAULT_MODEL, FOUR, NOW, "How much is a ticket?"),
            ask(FakeModel("NEXT"), DEFAULT_MODEL, FOUR, NOW, "How much is a ticket?"),
        ]
        sdk.flush()
        self.assertEqual(validate(sink.spans, rows),
                         {"invoke_agent": 5, "chat": 4, "execute_tool": 2})
        self.assertEqual([r["action"] for r in rows], ["NEXT", "FARE", "ASK", "ASK", "ASK"])
        self.assertEqual(rows[4]["reason"], "disagreement")
        self.assertEqual(rows[2]["tokens"], 0)
        self.assertIn("example.invalid", sdk.get_client().options["dsn"])
        self.assertEqual(len({r["trace"] for r in rows}), 5)

    def test_reject_out_of_range_and_bad_requests(self):
        configure(False)
        for text in ("", "a\nb", "x"*201):
            with self.assertRaises(ValueError):
                ask(FakeModel(None), DEFAULT_MODEL, FOUR, NOW, text)
        for t in ("2026-12-14", "2026-12-22", "2026-12-15T09:00:44", "2026-12-16T10:00Z"):
            with self.assertRaises(ValueError):
                ask(FakeModel(None), DEFAULT_MODEL, FOUR, datetime.fromisoformat(t), "Next train?")

    def test_portable_classifier_and_browser_week(self):
        if not shutil.which("node"):
            self.skipTest("Web calculations require Node")
        subprocess.run(["node", "desk_test.cjs"], cwd=ROOT, capture_output=True, check=True)
        data = json.loads(subprocess.check_output(["node", "metro_test.cjs"], cwd=ROOT))
        self.assertEqual(data, dict(comparisons=1209600, empty=0, later=31042, missing=1801,
                                    sha256="688f8e6b08435e872f462ca7f9a836e45e267919774a17273d1be6ba8d353755"))
