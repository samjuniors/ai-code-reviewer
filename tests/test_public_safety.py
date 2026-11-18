"""Security regressions for public-distribution error handling.

No credentials, network, external model, or non-disposable repo is accessed.
"""
from __future__ import annotations

import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from reviewer.cli import main
from reviewer.engine import review
from reviewer.gitdiff import GitReviewError, _git
from reviewer.policy import PolicyError, load_policy


class SafeErrorsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        subprocess.run(["git", "-C", str(self.root), "init", "-q"],
                       check=True, capture_output=True)

    def test_git_failure_does_not_echo_attacker_ref(self):
        marker = "PRIVATE_MARKER_DO_NOT_LOG_123"
        with self.assertRaises(GitReviewError) as captured:
            review(self.root, marker, "HEAD")
        self.assertEqual(str(captured.exception), "GIT_COMMAND_FAILED")
        self.assertNotIn(marker, str(captured.exception))

        errors = io.StringIO()
        with redirect_stderr(errors):
            exit_code = main(["review", "--repo", str(self.root),
                              "--base", marker, "--head", "HEAD"])
        self.assertEqual(exit_code, 2)
        self.assertNotIn(marker, errors.getvalue())

    def test_git_stderr_is_never_buffered_or_returned(self):
        fake = subprocess.CompletedProcess(args=[], returncode=128,
                                           stdout=b"", stderr=b"private-token")
        with patch("reviewer.gitdiff.subprocess.run", return_value=fake) as call:
            with self.assertRaisesRegex(GitReviewError, "^GIT_COMMAND_FAILED$"):
                _git(self.root, "rev-parse", "--verify", "invalid")
        self.assertEqual(call.call_args.kwargs["stderr"], subprocess.DEVNULL)

    def test_policy_invalid_json_and_private_name_do_not_echo(self):
        path = self.root / "PRIVATE_MARKER_DO_NOT_LOG_123.json"
        path.write_text("{not-json", encoding="utf-8")
        with self.assertRaises(PolicyError) as captured:
            load_policy(path)
        self.assertEqual(str(captured.exception), "INVALID_TASK_POLICY")
        self.assertNotIn("PRIVATE_MARKER", str(captured.exception))

    def test_policy_unknown_key_is_redacted(self):
        marker = "PRIVATE_MARKER_DO_NOT_LOG_123"
        path = self.root / "policy.json"
        path.write_text(json.dumps({marker: "ignored"}), encoding="utf-8")
        with self.assertRaises(PolicyError) as captured:
            load_policy(path)
        self.assertEqual(str(captured.exception), "UNKNOWN_TASK_POLICY_KEYS")
        self.assertNotIn(marker, str(captured.exception))


if __name__ == "__main__":
    unittest.main()
