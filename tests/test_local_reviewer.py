"""Tests against disposable Git repositories; no untrusted project code runs."""
from __future__ import annotations
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from reviewer.cli import main, markdown
from reviewer.engine import review
from reviewer.gitdiff import GitReviewError, parse_unified_diff
from reviewer.model import AddedLine
from reviewer.policy import PolicyError, TaskPolicy, check_task_scope, load_policy

class ParserTests(unittest.TestCase):
    def test_added_lines_and_exact_numbers(self):
        sample = """diff --git a/test.py b/test.py
--- a/test.py
+++ b/test.py
@@ -3,2 +3,3 @@
 a
-old
+new
+other
 a
"""
        self.assertEqual(parse_unified_diff(sample),
                         (AddedLine("test.py", 4, "new"), AddedLine("test.py", 5, "other")))

    def test_plusplus_source_is_not_header(self):
        sample = "diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n@@ -1 +1 @@\n-old\n+++n\n"
        self.assertEqual(parse_unified_diff(sample), (AddedLine("a.py", 1, "++n"),))

    def test_multiple_hunks(self):
        sample = "diff --git a/x.py b/x.py\n--- a/x.py\n+++ b/x.py\n@@ -1 +1 @@\n-old\n+first\n@@ -10 +10 @@\n-old\n+second\n"
        self.assertEqual(parse_unified_diff(sample),
                         (AddedLine("x.py", 1, "first"), AddedLine("x.py", 10, "second")))

    def test_git_quoted_path_uses_canonical_nul_name(self):
        sample = (
            'diff --git "a/tab\\tname.py" "b/tab\\tname.py"\n'
            '--- "a/tab\\tname.py"\n'
            '+++ "b/tab\\tname.py"\n'
            '@@ -0,0 +1 @@\n'
            "+subprocess.run('date', shell=True)\n"
        )
        path = "tab\tname.py"
        self.assertEqual(
            parse_unified_diff(sample, (path,)),
            (AddedLine(path, 1, "subprocess.run('date', shell=True)"),),
        )
        with self.assertRaisesRegex(GitReviewError, "DIFF_PATH_COUNT_MISMATCH"):
            parse_unified_diff(sample, ())
        with self.assertRaisesRegex(GitReviewError, "DIFF_PATH_COUNT_MISMATCH"):
            parse_unified_diff(sample, (path, "extra.py"))

    def test_source_unicode_separators_are_not_git_record_delimiters(self):
        for separator in ("\u0085", "\u2028", "\u2029", "\v", "\f", "\r"):
            with self.subTest(separator=repr(separator)):
                sample = (
                    "diff --git a/app.py b/app.py\n"
                    "--- a/app.py\n"
                    "+++ b/app.py\n"
                    "@@ -0,0 +1,2 @@\n"
                    "+prefix" + separator + "shell=True\n"
                    "+next\n"
                )
                self.assertEqual(
                    parse_unified_diff(sample, ("app.py",)),
                    (AddedLine("app.py", 1, "prefix" + separator + "shell=True"),
                     AddedLine("app.py", 2, "next")),
                )

    def test_deletions_ignored(self):
        sample = "diff --git a/a.py b/a.py\n--- a/a.py\n+++ /dev/null\n@@ -1 +0,0 @@\n-hi\n"
        self.assertEqual(parse_unified_diff(sample), ())

    def test_added_file_header_not_finding(self):
        sample = "diff --git a/a.py b/a.py\n--- /dev/null\n+++ b/a.py\n@@ -0,0 +1 @@\n+hello\n"
        self.assertEqual(parse_unified_diff(sample), (AddedLine("a.py", 1, "hello"),))

class PolicyTests(unittest.TestCase):
    def test_scope_rules(self):
        p = TaskPolicy(("src/*.py", "docs/*.md"), (".github/**",), ("Authentication works",))
        result = check_task_scope(("src/a.py", ".github/workflows/ci.yml"), p)
        self.assertEqual({f.rule_id for f in result}, {"POL001", "POL002"})

    def test_reject_unknown_keys(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "policy.json"
            path.write_text('{"unsafe_command":"run"}')
            with self.assertRaises(PolicyError):
                load_policy(path)

class GitIntegrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name)
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test")
        (self.repo / "app.py").write_text("print('ok')\n")
        self.git("add", ".")
        self.git("commit", "-qm", "first")
        (self.repo / "app.py").write_text(
            "print('ok')\nimport subprocess\nsubprocess.run('echo hi', shell=True)\n"
            "requests.get('https://example.com', verify=False)\n")
        (self.repo / "settings.py").write_text("TOKEN='AKIA1234567890ABCDEF'\n")
        self.git("add", ".")
        self.git("commit", "-qm", "second")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args],
                              check=True, capture_output=True).stdout

    def test_review_contains_findings_but_no_secret(self):
        r = review(self.repo, "HEAD~1", "HEAD")
        self.assertEqual({f["rule_id"] for f in r["findings"]}, {"PY001", "PY002", "SEC001"})
        self.assertEqual(len(r["changed_paths"]), 2)
        self.assertEqual(r["mode"], "local_static_only")
        self.assertFalse(r["acceptance_criteria_verified"])
        self.assertNotIn("AKIA1234567890ABCDEF", json.dumps(r))

    def test_known_provider_tokens_are_flagged_without_echoing_values(self):
        tokens = (
            "github_pat_" + "A" * 25,
            "ghp_" + "B" * 30,
            "sk-proj-" + "C" * 24,
        )
        placeholders = ("github_pat_example", "sk-short")
        lines = [f"TOKEN_{i} = {token!r}" for i, token in enumerate(tokens, 1)]
        lines.extend(f"PLACEHOLDER_{i} = {value!r}" for i, value in enumerate(placeholders, 1))
        path = "credentials.py"
        (self.repo / path).write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.git("add", "--", path)
        self.git("commit", "-qm", "credential pattern fixtures")
        report = review(self.repo, "HEAD~1", "HEAD")
        findings = [item for item in report["findings"] if item["rule_id"] == "SEC001"]
        self.assertEqual([item["line"] for item in findings], [1, 2, 3])
        serialized = json.dumps(report)
        for token in tokens:
            self.assertNotIn(token, serialized)

    def test_empty_diff_rejected(self):
        with self.assertRaises(GitReviewError):
            review(self.repo, "HEAD", "HEAD")

    def test_bounded_diff(self):
        with self.assertRaises(GitReviewError):
            review(self.repo, "HEAD~1", "HEAD", max_bytes=10)

    def test_explicit_scope_and_unverified_criteria(self):
        p = TaskPolicy(("docs/*.md",), ("settings.py",), ("API endpoint correct",))
        r = review(self.repo, "HEAD~1", "HEAD", p)
        self.assertIn("POL001", {f["rule_id"] for f in r["findings"]})
        self.assertIn("POL002", {f["rule_id"] for f in r["findings"]})
        self.assertFalse(r["acceptance_criteria_verified"])
        self.assertIn("NOT VERIFIED", markdown(r))

    def test_read_only(self):
        before = self.git("status", "--porcelain")
        review(self.repo, "HEAD~1", "HEAD")
        self.assertEqual(before, self.git("status", "--porcelain"))

    def test_quoted_git_filenames_are_reviewed_not_silently_skipped(self):
        filenames = ("unicode-🐛.py", "unicode-✅.py")
        if os.name != "nt":
            filenames += ("tab\tcase.py",)
        for name in filenames:
            (self.repo / name).write_text("subprocess.run('date', shell=True)\n", encoding="utf-8")
            self.git("add", "--", name)
        self.git("commit", "-qm", "special-character filenames")
        report = review(self.repo, "HEAD~1", "HEAD")
        matches = {f["path"] for f in report["findings"] if f["rule_id"] == "PY001"}
        self.assertEqual(matches, set(filenames))
        self.assertTrue(set(filenames).issubset(set(report["changed_paths"])))

    def test_valid_source_unicode_separator_does_not_hide_static_finding(self):
        path = "unicode_separator.py"
        # U+2028 is legal inside this Python string literal, but splitlines()
        # used to lose the rule after it when parsing the Git patch.
        (self.repo / path).write_text(
            'print("hello\u2028world"); subprocess.run("echo", shell=True)\n',
            encoding="utf-8",
        )
        self.git("add", "--", path)
        self.git("commit", "-qm", "unicode separator in source line")
        result = review(self.repo, "HEAD~1", "HEAD")
        self.assertTrue(any(
            f["rule_id"] == "PY001" and f["path"] == path and f["line"] == 1
            for f in result["findings"]
        ))

    def test_rev_argument_rejected(self):
        with self.assertRaises(GitReviewError):
            review(self.repo, "--output=/tmp/hack", "HEAD")

if __name__ == "__main__":
    unittest.main()
