"""Exercise the calculations used on the public pages independently of any browser."""
import json
from html.parser import HTMLParser
from pathlib import Path
import re
import shutil
import subprocess
import unittest
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"


class Elements(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.ids = []
        self.images = []
        self.files = []
        self.scripts = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if "id" in fields:
            self.ids.append(fields["id"])
        if tag == "img":
            self.images.append(fields)
        if tag == "script":
            self.scripts.append(fields["src"])
        self.files.extend(fields[k] for k in ("href", "src", "poster") if k in fields)


class LabTest(unittest.TestCase):
    def test_local_assets_anchors_and_controls(self):
        pages = {p.name: Elements(p.read_text()) for p in DOCS.glob("*.html")}
        for name, page in pages.items():
            self.assertEqual(len(page.ids), len(set(page.ids)))
            for image in page.images:
                self.assertIn("alt", image)
            for path in page.files:
                link = urlsplit(path)
                if link.scheme:
                    self.assertEqual(link.scheme, "https")
                    continue
                filename = "index.html" if link.path == "./" else link.path or name
                self.assertTrue((DOCS / filename).is_file(), path)
                if link.fragment:
                    self.assertIn(link.fragment, pages[filename].ids, path)
            for script in page.scripts:
                js = (DOCS / script).read_text()
                # Detect calls to DOM helpers, never methods like URLSearchParams.get().
                match = re.search(r"const (el|get|\$) = id => document\.getElementById\(id\)", js)
                if match:
                    helper = re.escape(match.group(1))
                    for target in re.findall(r'(?<![\w$.])' + helper + r'\("([\w-]+)"\)', js):
                        self.assertIn(target, page.ids, (name, script, target))

    @unittest.skipUnless(shutil.which("node"), "Node is optional for testing browser calculations")
    def test_all_web_receipts_and_penalties(self):
        script = """
        const kit = require('./docs/metrics.js'), clock = require('./docs/clock.js');
        const fixture = JSON.parse(require('fs').readFileSync(0,'utf8'));
        const study = require('./docs/receipts.json').records;
        const assert = require('node:assert/strict');
        let checked = 0;
        for (const q of study) {
          for (const p of kit.policies) {
            const row = q.turns[p];
            assert.equal(kit.result(row.action, q.when, fixture, clock).code, row.choice);
            checked++;
          }
          for(const verb of ['FARE','NEXT']) for(const stop of ['MILL','PIER','HILL']) {
            assert.ok(kit.result(verb+' '+stop, q.when, fixture, clock).text);
          }
        }
        assert.throws(() => kit.result('FARE PARK', study[0].when, fixture, clock));
        const pilot = kit.summarize(study.filter(q => q.split === 'pilot'), 'free');
        assert.equal(pilot.total, 72);
        assert.equal(pilot.tools, 58);
        assert.equal(pilot.correct, 58);
        assert.equal(pilot.unanswered, 14);
        assert.equal(pilot.tokens, 6967);
        const subset = study.filter(q => q.split === 'fresh');
        const correct = [...kit.policies, 'rules'].map(p => kit.summarize(subset, p).correct);
        assert.deepEqual(correct, [44, 67, 55, 45]);
        for (let units=0; units<=60; units++) {
          const w=units/10;
          assert.deepEqual(kit.balance(study,w).map(c=>c.penalty), [26+13*w,77*w,12+11*w,27+6*w]);
        }
        process.stdout.write(JSON.stringify({checked}));
        """
        data = (DOCS / "data.js").read_text().removeprefix("const nightline = ").strip().removesuffix(";")
        check = subprocess.run(["node", "-e", script], cwd=ROOT, text=True, input=data,
                               capture_output=True)
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertEqual(json.loads(check.stdout)["checked"], 648)


if __name__ == "__main__":
    unittest.main()
