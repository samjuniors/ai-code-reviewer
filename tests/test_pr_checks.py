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

    def test_summary_suppresses_untrusted_links_images_and_terminal_controls(self):
        report = self.sample()
        report["findings"][0]["path"] = "src/![tracker](https://example.invalid/collect)\x1b[31m\x9b\u2028.py"
        report["findings"][0]["summary"] = "[click](https://example.invalid) *urgent*\u0085\u2029"
        out = summarize(report)
        self.assertIn(r"\!\[tracker\]\(https://example.invalid/collect\)", out)
        self.assertIn(r"\[click\]\(https://example.invalid\)", out)
        self.assertIn(r"\*urgent\*", out)
        self.assertNotIn("![tracker](", out)
        self.assertNotIn("[click](", out)
        for forbidden in ("\x1b", "\x9b", "\u0085", "\u2028", "\u2029"):
            self.assertNotIn(forbidden, out)
        self.assertIn("UNVERIFIED", out)

    def test_summary_keeps_normal_filename_location(self):
        self.assertIn("src/a.py:5", summarize(self.sample()))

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

    def test_annotations_strip_terminal_controls_and_unicode_line_separators(self):
        report = self.sample()
        report["findings"][0]["path"] = "src/\x1b[31m\u2028item.py"
        report["findings"][0]["summary"] = "issue\x00\x7f\u0085\u2029\n::error::injected"
        item = annotations(report)[0]
        for forbidden in ("\x1b", "\x00", "\x7f", "\u0085", "\u2028", "\u2029", "\n"):
            self.assertNotIn(forbidden, item)
        self.assertIn("%0A", item)
        self.assertIn("::warning file=", item)
        self.assertNotIn("\n::error::", item)

    def test_lone_surrogates_encode_safely_as_utf8(self):
        report = self.sample()
        report["findings"][0]["path"] = "src/bad_\udcff.py"
        report["findings"][0]["summary"] = "note \udcfe"
        summary = summarize(report)
        items = annotations(report)
        self.assertEqual(len(items), 1)
        summary.encode("utf-8")
        items[0].encode("utf-8")
        self.assertIn("\ufffd", summary)
        self.assertIn("\ufffd", items[0])

    def test_boolean_and_oversized_lines_do_not_generate_annotations(self):
        report = self.sample()
        for invalid in (True, 2147483648, 0):
            report["findings"][0]["line"] = invalid
            self.assertEqual(annotations(report), [])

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
