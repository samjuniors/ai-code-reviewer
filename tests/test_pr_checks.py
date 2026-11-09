"""Offline safety tests for PR check summaries and workflow annotations."""
import tempfile
import unittest
from pathlib import Path
from reviewer.pr_checks import summarize, annotations, append_summary


class PRCheckTests(unittest.TestCase):
    def sample(self):
        return {"base_sha": "0" * 40, "head_sha": "1" * 40,
                "findings": [{"rule_id": "SEC001", "severity": "high",
                              "path": "src/a.py", "line": 5, "summary": "Maybe a secret"}]}

    def test_summary_escapes_markdown(self):
        report = self.sample()
        report["findings"][0]["summary"] = "Test | <script>alert(1)</script>"
        out = summarize(report)
        self.assertIn("\\|", out)
        self.assertNotIn("<script>", out)
        self.assertIn("UNVERIFIED", out)

    def test_no_findings_is_not_approval(self):
        report = self.sample()
        report["findings"] = []
        self.assertIn("not a clean-code guarantee", summarize(report))

    def test_annotations_escape_command_injection(self):
        report = self.sample()
        report["findings"][0]["path"] = "a\n::error file=foo"
        report["findings"][0]["summary"] = "hello%\n::error::evil"
        items = annotations(report)
        self.assertEqual(len(items), 1)
        self.assertNotIn("\n", items[0])
        self.assertIn("%0A", items[0])
        self.assertIn("%25", items[0])
        self.assertTrue(items[0].startswith("::warning file="))

    def test_missing_line_has_no_annotation(self):
        report = self.sample()
        report["findings"][0]["line"] = None
        self.assertEqual(annotations(report), [])

    def test_summary_file_must_exist(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / "summary.md"
            with self.assertRaises(ValueError):
                append_summary(file, "hello")
            file.write_text("")
            append_summary(file, "hello")
            self.assertEqual(file.read_text(), "hello")

    def test_relative_output_path_denied(self):
        with self.assertRaises(ValueError):
            append_summary(Path("summary.md"), "hello")


if __name__ == "__main__":
    unittest.main()
