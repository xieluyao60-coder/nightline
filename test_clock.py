"""Cross-check the browser's clock against Python without a browser dependency."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from dataclasses import asdict

from timetable import departures, CALLS, CASES
from export_demo import package

ROOT = Path(__file__).resolve().parent


class BrowserClockTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node is optional for testing the web demo")
    def test_all_explanations_show_the_missing_service_day(self):
        script = """
        const explain = require('./docs/explain.js');
        const clock = require('./docs/clock.js');
        const {calls, rows, cases} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
        const captions = rows.map(r => explain(cases.find(c => c.key === r.case), r, calls, clock));
        process.stdout.write(JSON.stringify(captions));
        """
        recording = (ROOT / "docs/data.js").read_text().removeprefix("const nightline = ")
        payload = recording.strip().removesuffix(";")
        data = json.loads(payload)
        results = subprocess.run(["node", "-e", script], cwd=ROOT, input=payload,
                                 text=True, capture_output=True, check=True)
        expected = {c.key: c.expected for c in CASES}
        checked = 0
        for row, caption in zip(data["rows"], json.loads(results.stdout), strict=True):
            self.assertNotRegex(caption, r"undefined|null|NaN")
            code = expected[row["case"]]
            if row["mode"] == "calendar" and code != row["choice"]:
                missed = next(c for c in CALLS if c.train == code)
                self.assertNotIn(missed.service_day, row["events"][1]["service_days"])
                for detail in (missed.service_day, missed.train, missed.clock):
                    self.assertIn(detail, caption)
                checked += 1
        self.assertEqual(checked, 6)

    @unittest.skipUnless(shutil.which("node"), "Node is optional for testing the web demo")
    def test_clock_parity(self):
        start = datetime(2026, 12, 17, 12)
        checks = [("PIER", start + timedelta(minutes=i)) for i in range(48 * 60)]
        checks += [(station, datetime.fromisoformat(case.when))
                   for station in ("HILL", "MILL") for case in CASES]
        fixture = {"calls": [asdict(c) for c in CALLS],
                   "checks": [(s, int(t.replace(tzinfo=timezone.utc).timestamp() * 1000))
                              for s, t in checks]}
        script = """
        const clock = require('./docs/clock.js');
        const {calls,checks} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
        const result = checks.map(([s, t]) => [true, false].map(calendar =>
            clock.search(calls, s, t, calendar).map(c => [c.train,
                clock.dateKey(c.at) + 'T' + clock.time(c.at)])));
        process.stdout.write(JSON.stringify(result));
        """
        data = subprocess.run(["node", "-e", script], cwd=ROOT, check=True,
                              text=True, input=json.dumps(fixture), capture_output=True)
        actual = json.loads(data.stdout)
        self.assertEqual(len(actual), len(checks))
        for (station, now), pair in zip(checks, actual, strict=True):
            for mode, rows in zip(("calendar", "merged"), pair, strict=True):
                expected = departures(station, now, mode)[1]
                self.assertEqual(rows, [[r["train"], r["at"]] for r in expected],
                                 (station, now, mode))

    def test_published_recording(self):
        source = (ROOT / "docs/data.js").read_text(encoding="utf-8")
        data = json.loads(source.removeprefix("const nightline = ").strip().removesuffix(";"))
        self.assertEqual([asdict(c) for c in CASES], data["cases"])
        self.assertEqual([asdict(c) for c in CALLS], data["calls"])
        self.assertEqual(len({r["id"] for r in data["rows"]}), 30)
        expected = {c.key: c.expected for c in CASES}
        for mode, correct, calls, tokens in [
            ("calendar", 4, 19, 1487), ("merged", 9, 19, 1574), ("direct", 10, 10, 954)
        ]:
            rows = [r for r in data["rows"] if r["mode"] == mode]
            self.assertEqual(len(rows), 10)
            self.assertEqual(sum(expected[r["case"]] == r["choice"] for r in rows), correct)
            self.assertEqual(sum(r["tokens"] for r in rows), tokens)
            self.assertEqual(sum("input" in e for r in rows for e in r["events"]), calls)
            for row in rows:
                self.assertEqual(sum(e.get("input", 0) + e.get("output", 0)
                                     for e in row["events"]), row["tokens"])

    def test_reject_unrelated_recording(self):
        with self.assertRaises(ValueError):
            package([])


if __name__ == "__main__":
    unittest.main()
