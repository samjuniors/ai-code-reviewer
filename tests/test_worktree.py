"""Disposable Git worktree fixtures; no external code or model execution."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from reviewer.worktree import review_worktree


class WorktreeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name)
        self.git("init", "-q")
        self.git("config", "user.email", "fixture@example.org")
        self.git("config", "user.name", "Fixture")
        (self.repo / "app.py").write_text("x=1\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        (self.repo / "app.py").write_text("x=1\nrun('x', shell=True)\n")
        self.git("add", "app.py")
        (self.repo / "app.py").write_text(
            "x=1\nrun('x', shell=True)\nrequests.get('u', verify=False)\n")
        (self.repo / "new_secret.py").write_text("TOKEN='AKIA1234567890ABCDEF'\n")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args],
                              check=True, capture_output=True).stdout

    def test_staged_scope(self):
        r = review_worktree(self.repo, "staged")
        self.assertEqual({f["rule_id"] for f in r["findings"]}, {"PY001"})
        self.assertEqual(r["untracked_paths_not_reviewed"], ["new_secret.py"])

    def test_unstaged_scope(self):
        r = review_worktree(self.repo, "unstaged")
        self.assertEqual({f["rule_id"] for f in r["findings"]}, {"PY002"})

    def test_combined_scope(self):
        r = review_worktree(self.repo, "all")
        self.assertEqual({f["rule_id"] for f in r["findings"]}, {"PY001", "PY002"})

    def test_read_only(self):
        before = self.git("status", "--porcelain")
        review_worktree(self.repo, "all")
        self.assertEqual(self.git("status", "--porcelain"), before)

    def test_staged_git_quoted_filename_is_reviewed(self):
        path = "tab\tstaged.py" if os.name != "nt" else "unicode-🐛-staged.py"
        (self.repo / path).write_text("requests.get('u', verify=False)\n", encoding="utf-8")
        self.git("add", "--", path)
        report = review_worktree(self.repo, "staged")
        self.assertTrue(any(f["rule_id"] == "PY002" and f["path"] == path
                            for f in report["findings"]))
        self.assertIn(path, report["changed_paths"])

    def test_staged_unicode_separator_does_not_hide_static_finding(self):
        path = "unicode_separator_staged.py"
        (self.repo / path).write_text(
            'print("hello\u2028world"); requests.get("x", verify=False)\n',
            encoding="utf-8",
        )
        self.git("add", "--", path)
        report = review_worktree(self.repo, "staged")
        self.assertTrue(any(
            f["rule_id"] == "PY002" and f["path"] == path and f["line"] == 1
            for f in report["findings"]
        ))

    def test_bad_scope_blocked(self):
        with self.assertRaises(Exception):
            review_worktree(self.repo, "remote")

    def test_staged_non_utf8_filename_preserves_distinct_paths(self):
        import errno
        if os.name == "nt":
            self.skipTest("POSIX non-UTF-8 filename bytes are not supported on Windows")
        p1 = (b"wt_\xff.py").decode("utf-8", "surrogateescape")
        p2 = (b"wt_\xfe.py").decode("utf-8", "surrogateescape")
        try:
            (self.repo / p1).write_text("requests.get('u', verify=False)\n")
            (self.repo / p2).write_text("requests.get('u', verify=False)\n")
        except OSError as exc:
            if exc.errno == errno.EILSEQ:
                self.skipTest("Filesystem rejects non-UTF-8 filename bytes (e.g. macOS APFS)")
            raise
        self.git("add", "--", p1, p2)
        report = review_worktree(self.repo, "staged")
        self.assertIn(p1, report["changed_paths"])
        self.assertIn(p2, report["changed_paths"])
        self.assertEqual(
            {f["path"] for f in report["findings"] if f["rule_id"] == "PY002"},
            {p1, p2},
        )


if __name__ == "__main__":
    unittest.main()
