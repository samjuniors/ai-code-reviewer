"""Offline checks for opt-in Git hook and GitHub PR workflow examples."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WorkflowManifestTests(unittest.TestCase):
    def test_pr_workflow_uses_minimum_permissions(self):
        s = (ROOT / "integrations/github/pr-review.yml.example").read_text(encoding="utf-8")
        self.assertIn("  pull_request:", s)
        self.assertNotIn("pull_request_target:", s)
        self.assertIn("permissions:\n  contents: read", s)
        self.assertIn("persist-credentials: false", s)
        self.assertEqual(s.count("persist-credentials: false"), 2)
        self.assertIn("timeout-minutes: 10", s)

    def test_pr_head_is_data_only(self):
        s = (ROOT / "integrations/github/pr-review.yml.example").read_text(encoding="utf-8")
        self.assertIn("ref: ${{ github.event.pull_request.base.sha }}", s)
        self.assertIn("ref: ${{ github.event.pull_request.head.sha }}", s)
        self.assertIn("git -C trusted fetch", s)
        self.assertIn("cd trusted && python -m reviewer pr-check", s)
        self.assertNotIn("cd candidate &&", s)
        self.assertNotIn("pip install", s)

    def test_no_pr_comment_or_secret_upload(self):
        s = (ROOT / "integrations/github/pr-review.yml.example").read_text(encoding="utf-8")
        self.assertNotIn("pull-requests: write", s)
        self.assertNotIn("issues: write", s)
        self.assertNotIn("pull_request_review", s)
        self.assertNotIn("curl ", s)
        self.assertNotIn("ai-review-local", s)

    def test_hook_requires_owner_install(self):
        s = (ROOT / "integrations/git-hooks/pre-push.example").read_text(encoding="utf-8")
        self.assertIn("OPTIONAL example only", s)
        self.assertIn('-m reviewer pre-push-check', s)
        self.assertIn("PY=python3", s)
        self.assertIn("AICODE_PUSH_BASE", s)
        self.assertNotIn("git push", s)
        self.assertNotIn("git config core.hooksPath", s)

    def test_pr_workflow_pins_actions_to_full_commit_sha(self):
        import re
        for rel, min_count in (
            ("integrations/github/pr-review.yml.example", 3),
            ("integrations/github/pr-ai-review.yml.example", 3),
            (".github/workflows/validate.yml", 2),
        ):
            with self.subTest(workflow=rel):
                s = (ROOT / rel).read_text(encoding="utf-8")
                uses_lines = re.findall(r"^\s*(?:-\s*)?uses:\s*([^\s#]+)", s, flags=re.MULTILINE)
                self.assertGreaterEqual(len(uses_lines), min_count)
                for ref in uses_lines:
                    self.assertRegex(ref, r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+@[0-9a-f]{40}$")

    def test_ai_pr_workflow_blocks_forks_and_uses_safe_trigger(self):
        s = (ROOT / "integrations/github/pr-ai-review.yml.example").read_text(encoding="utf-8")
        self.assertIn("  pull_request:", s)
        self.assertNotIn("pull_request_target:", s)
        self.assertIn("if: github.event.pull_request.head.repo.full_name == github.repository", s)
        self.assertEqual(s.count("persist-credentials: false"), 2)
        self.assertIn("cd trusted && python -m reviewer ai-review", s)
        self.assertIn("cd trusted && python -m reviewer pr-publish", s)
        self.assertNotIn("cd candidate &&", s)
        self.assertNotIn("APPROVE", s.replace("never APPROVE/REQUEST_CHANGES", ""))
        self.assertNotIn("REQUEST_CHANGES", s.replace("never APPROVE/REQUEST_CHANGES", ""))


if __name__ == "__main__":
    unittest.main()
