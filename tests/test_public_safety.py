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
from reviewer.policy import PolicyError, TaskPolicy, check_task_scope, load_policy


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
        class EmptyPipe:
            def read1(self, size):
                return b""
            def close(self):
                pass

        class FailedProcess:
            stdout = EmptyPipe()
            def wait(self, timeout=None):
                return 128
            def kill(self):
                pass

        with patch("reviewer.gitdiff.subprocess.Popen", return_value=FailedProcess()) as call:
            with self.assertRaisesRegex(GitReviewError, "^GIT_COMMAND_FAILED$"):
                _git(self.root, "rev-parse", "--verify", "invalid")
        self.assertEqual(call.call_args.kwargs["stderr"], subprocess.DEVNULL)
        self.assertEqual(call.call_args.kwargs["stdout"], subprocess.PIPE)

    def test_git_output_limit_kills_producer_before_spooling_over_cap(self):
        class ChunkedPipe:
            def __init__(self):
                self.chunks = [b"12345678", b"abcdefgh", b"must-not-be-read"]
            def read1(self, size):
                return self.chunks.pop(0) if self.chunks else b""
            def close(self):
                pass

        class OversizedProcess:
            def __init__(self):
                self.stdout = ChunkedPipe()
                self.killed = False
            def wait(self, timeout=None):
                return -9 if self.killed else 0
            def kill(self):
                self.killed = True

        class TrackingTemp:
            def __init__(self):
                self.buffer = bytearray()
                self.max_written = 0
                self.position = 0
            def write(self, data):
                self.buffer.extend(data)
                self.position = len(self.buffer)
                self.max_written = max(self.max_written, self.position)
                return len(data)
            def tell(self):
                return self.position
            def seek(self, position):
                self.position = position
            def read(self):
                return bytes(self.buffer[self.position:])
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False

        process = OversizedProcess()
        temp_files = []
        def make_temp():
            temp = TrackingTemp()
            temp_files.append(temp)
            return temp

        with patch("reviewer.gitdiff.subprocess.Popen", return_value=process), \
             patch("reviewer.gitdiff.tempfile.TemporaryFile", side_effect=make_temp):
            with self.assertRaisesRegex(GitReviewError, "exceeds limit"):
                _git(self.root, "diff", max_bytes=10)

        self.assertTrue(process.killed)
        self.assertLessEqual(temp_files[0].max_written, 10)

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

    def test_policy_report_evidence_withholds_original_glob(self):
        policy = TaskPolicy(("private-acceptance-marker/need*.md",),
                            ("src/[s]ecret.py",), ())
        findings = check_task_scope(("src/secret.py",), policy)
        self.assertEqual({f.rule_id for f in findings}, {"POL001", "POL002"})
        data = json.dumps([f.as_dict() for f in findings])
        self.assertNotIn("private-acceptance-marker", data)
        self.assertNotIn("src/[s]ecret.py", data)
        self.assertIn("pattern withheld", data)

    def test_deeply_nested_json_files_are_sanitized(self):
        path = self.root / "deep.json"
        path.write_text("[" * 10_000 + "0" + "]" * 10_000, encoding="utf-8")
        commands = (
            ["review", "--repo", str(self.root), "--policy", str(path)],
            ["ci-triage", "--input", str(path)],
            ["fix-plan", "--review", str(path)],
        )
        for args in commands:
            errors = io.StringIO()
            with self.subTest(command=args[0]), redirect_stderr(errors):
                self.assertEqual(main(args), 2)
                self.assertNotIn("Traceback", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
