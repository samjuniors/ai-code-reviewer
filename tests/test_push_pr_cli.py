"""End-to-end CLI tests of optional push/PR commands with disposable Git commits."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from reviewer.cli import main


class PushPRCLITests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q")
        self.git("config", "user.email", "fixture@example.com")
        self.git("config", "user.name", "Fixture")
        (self.repo / "app.py").write_text("x = 1\n")
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        self.base = self.git("rev-parse", "HEAD").strip()
        (self.repo / "app.py").write_text("x = 1\nrequests.get('https://example.com', verify=False)\n")
        self.git("add", ".")
        self.git("commit", "-qm", "head")
        self.head = self.git("rev-parse", "HEAD").strip()

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args],
                              capture_output=True, text=True, check=True).stdout

    def test_prepush_blocks_high_severity(self):
        stdin = f"refs/heads/main {self.head} refs/heads/main {self.base}\n"
        out = StringIO()
        with patch.object(sys, "stdin", StringIO(stdin)), redirect_stdout(out):
            code = main(["pre-push-check", "--repo", str(self.repo)])
        self.assertEqual(code, 3)
        self.assertEqual(json.loads(out.getvalue())["status"], "BLOCKED")

    def test_prepush_can_allow_if_none_threshold(self):
        stdin = f"refs/heads/main {self.head} refs/heads/main {self.base}\n"
        out = StringIO()
        with patch.object(sys, "stdin", StringIO(stdin)), redirect_stdout(out):
            code = main(["pre-push-check", "--repo", str(self.repo), "--fail-on", "none"])
        self.assertEqual(code, 0)
        self.assertFalse(json.loads(out.getvalue())["code_safe_or_tested"])

    def test_pr_check_emits_report_and_annotations(self):
        summary = self.repo.parent / ("pr-summary-" + self.head[:10] + ".md")
        try:
            summary.write_text("")
            out = StringIO()
            with redirect_stdout(out):
                code = main(["pr-check", "--repo", str(self.repo), "--base", self.base,
                             "--head", self.head, "--summary-file", str(summary),
                             "--emit-annotations"])
            self.assertEqual(code, 3)
            self.assertIn("UNVERIFIED", summary.read_text())
            self.assertIn("::warning file=app.py,line=2", out.getvalue())
        finally:
            summary.unlink(missing_ok=True)

    def test_pr_check_is_read_only(self):
        before = self.git("status", "--porcelain")
        with redirect_stdout(StringIO()):
            main(["pr-check", "--repo", str(self.repo), "--base", self.base, "--head", self.head])
        self.assertEqual(self.git("status", "--porcelain"), before)

    def test_non_utf8_filename_does_not_crash_cli_or_pr_check(self):
        import errno
        import os
        if os.name == "nt":
            self.skipTest("POSIX non-UTF-8 filename bytes are not supported on Windows")
        bad_path = (b"evil_\xff.py").decode("utf-8", "surrogateescape")
        try:
            (self.repo / bad_path).write_text("requests.get('https://example.invalid', verify=False)\n")
        except OSError as exc:
            if exc.errno == errno.EILSEQ:
                self.skipTest("Filesystem rejects non-UTF-8 filename bytes (e.g. macOS APFS)")
            raise
        self.git("add", "-A")
        self.git("commit", "-qm", "non-utf8 path")
        head = self.git("rev-parse", "HEAD").strip()
        for args, expected_rc in (
            (["review", "--repo", str(self.repo), "--base", self.head, "--head", head, "--format", "json"], 0),
            (["review", "--repo", str(self.repo), "--base", self.head, "--head", head, "--format", "markdown"], 0),
            (["pr-check", "--repo", str(self.repo), "--base", self.head, "--head", head, "--emit-annotations"], 3),
        ):
            out = StringIO()
            with self.subTest(cmd=args[0], fmt=args[-1]), redirect_stdout(out):
                self.assertEqual(main(args), expected_rc)
                out.getvalue().encode("utf-8")
        # Confirm JSON output stays lossless and parseable.
        out = StringIO()
        with redirect_stdout(out):
            main(["review", "--repo", str(self.repo), "--base", self.head, "--head", head, "--format", "json"])
        parsed = json.loads(out.getvalue())
        self.assertEqual(parsed["changed_paths"], [bad_path])
        self.assertEqual(parsed["findings"][0]["rule_id"], "PY002")


if __name__ == "__main__":
    unittest.main()
