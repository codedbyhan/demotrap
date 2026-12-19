import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from demotrap.cli import main  # noqa: E402
from demotrap.report import render_html, render_json, render_markdown  # noqa: E402
from demotrap.scanner import scan, summarize  # noqa: E402

BAD = ROOT / "examples" / "bad-theme"
CLEAN = ROOT / "examples" / "clean-theme"


class BadThemeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.findings = scan(BAD)
        cls.rules = {f.rule for f in cls.findings}

    def test_finds_core_demo_content(self):
        for rule in ("star-rating", "review-count", "placeholder-brand",
                     "bundle-discount", "free-shipping-claim",
                     "countdown-or-low-stock", "lorem-ipsum",
                     "emoji-benefits", "repeated-review-text"):
            self.assertIn(rule, self.rules, rule)

    def test_345_reviews_exact_text(self):
        hits = [f for f in self.findings if "345 Reviews" in f.text]
        self.assertTrue(hits)
        self.assertEqual(hits[0].block, "rating_stars_KqJMmE")

    def test_disabled_block_is_medium_not_high(self):
        rating = [f for f in self.findings
                  if f.rule == "star-rating" and f.enabled is False]
        self.assertTrue(rating)
        self.assertTrue(all(f.severity == "medium" for f in rating))

    def test_enabled_findings_are_high(self):
        enabled_high = [f for f in self.findings
                        if f.enabled is True and f.severity == "high"]
        self.assertTrue(enabled_high)

    def test_every_finding_has_fix_and_file(self):
        for f in self.findings:
            self.assertTrue(f.fix)
            self.assertTrue(f.file)
            self.assertTrue(f.text)


class CleanThemeTests(unittest.TestCase):
    def test_no_high_or_medium_false_positives(self):
        findings = scan(CLEAN)
        bad = [f for f in findings if f.severity in ("high", "medium")]
        self.assertEqual(bad, [], f"false positives: {bad}")

    def test_summary_zero_high(self):
        self.assertEqual(summarize(scan(CLEAN))["high"], 0)


class ZipAndReportTests(unittest.TestCase):
    def test_zip_scan_matches_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            zpath = Path(tmp) / "theme.zip"
            with zipfile.ZipFile(zpath, "w") as zf:
                for f in BAD.rglob("*"):
                    if f.is_file():
                        zf.write(f, f.relative_to(BAD))
            self.assertEqual({f.rule for f in scan(zpath)},
                             {f.rule for f in scan(BAD)})

    def test_exports(self):
        findings = scan(BAD)
        data = json.loads(render_json(findings, "bad"))
        self.assertEqual(data["summary"]["total"], len(findings))
        self.assertIn("345 Reviews", render_markdown(findings, "bad"))
        html = render_html(findings, "bad")
        self.assertIn("<table>", html)
        self.assertIn("DemoTrap", html)

    def test_cli_exit_codes(self):
        self.assertEqual(main(["scan", str(BAD)]), 1)
        self.assertEqual(main(["scan", str(CLEAN)]), 0)
        self.assertEqual(main(["scan", str(BAD), "--fail-on", "never"]), 0)
        self.assertEqual(main(["scan", "/nonexistent/path"]), 2)

    def test_cli_output_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "report.md"
            main(["scan", str(BAD), "--format", "markdown", "-o", str(out)])
            self.assertIn("DemoTrap report", out.read_text())


if __name__ == "__main__":
    unittest.main()
