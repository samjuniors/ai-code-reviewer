"""Offline pre-push guard tests using only disposable local Git history."""
import subprocess
import tempfile
import unittest
from pathlib import Path

from reviewer.prepush import PushGuardError, check_push, parse_push_input


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


class PrepushTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.repo = Path(directory.name)
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.name", "Tester")
        git(self.repo, "config", "user.email", "test@example.com")
        (self.repo / "app.py").write_text("x=1\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "base")
        self.base = git(self.repo, "rev-parse", "HEAD")
        (self.repo / "app.py").write_text('x=1\nimport subprocess\nsubprocess.run("x",shell=True)\n')
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "head")
        self.head = git(self.repo, "rev-parse", "HEAD")

    def lines(self, remote=None, local=None):
        return f"refs/heads/main {local or self.head} refs/heads/main {remote or self.base}\n"

    def fake_review(self, repo, base, head, **kw):
        return {"base_sha": base, "head_sha": head, "diff_sha256": "abc",
                "findings": [{"rule_id": "PY001", "severity": "medium"}]}

    def test_default_high_allows_medium(self):
        result = check_push(self.repo, self.lines(), reviewer=self.fake_review)
        self.assertEqual(result["status"], "NO_BLOCKING_STATIC_FINDINGS_UNVERIFIED")
        self.assertFalse(result["code_safe_or_tested"])

    def test_medium_gate_blocks(self):
        result = check_push(self.repo, self.lines(), fail_on="medium", reviewer=self.fake_review)
        self.assertEqual(result["checks"][0]["reason"], "STATIC_SEVERITY_GATE")

    def test_new_branch_requires_base(self):
        result = check_push(self.repo, self.lines(remote="0" * 40), reviewer=self.fake_review)
        self.assertEqual(result["checks"][0]["reason"], "NEW_BRANCH_REQUIRES_EXPLICIT_BASE")

    def test_new_branch_explicit_base(self):
        result = check_push(self.repo, self.lines(remote="0" * 40),
                            new_branch_base=self.base, reviewer=self.fake_review)
        self.assertEqual(result["status"], "NO_BLOCKING_STATIC_FINDINGS_UNVERIFIED")

    def test_no_new_commits_skips(self):
        result = check_push(self.repo, self.lines(remote=self.head), reviewer=self.fake_review)
        self.assertEqual(result["checks"][0]["status"], "SKIPPED_NO_CHANGES")

    def test_invalid_stdin_blocks(self):
        for entry in ("ref 123 ref 456\n", "bad", "x\x00", "x" * 64001):
            with self.subTest(entry=entry[:12]), self.assertRaises(PushGuardError):
                parse_push_input(entry)

    def test_missing_remote_base_blocks(self):
        result = check_push(self.repo, self.lines(remote="f" * 40), reviewer=self.fake_review)
        self.assertEqual(result["checks"][0]["reason"], "BASE_COMMIT_NOT_AVAILABLE_FETCH_REQUIRED")

    def test_deleted_branch_skips(self):
        result = check_push(self.repo, self.lines(remote=self.head, local="0" * 40),
                            reviewer=self.fake_review)
        self.assertEqual(result["checks"][0]["status"], "SKIPPED_DELETION")

    def test_no_worktree_changes(self):
        before = git(self.repo, "status", "--porcelain")
        check_push(self.repo, self.lines(), reviewer=self.fake_review)
        self.assertEqual(git(self.repo, "status", "--porcelain"), before)


if __name__ == "__main__":
    unittest.main()
