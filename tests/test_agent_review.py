"""Offline host-authored AI-review evidence tests with disposable Git fixtures."""
from __future__ import annotations

import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from reviewer.agent_review import AgentReviewError, validate_agent_findings
from reviewer.cli import main
from reviewer.experiment import prepare_packet
from reviewer.mcp_server import dispatch
from reviewer.policy import TaskPolicy


class HostAgentEvidenceTests(unittest.TestCase):
    def setUp(self):
        handle = tempfile.TemporaryDirectory()
        self.addCleanup(handle.cleanup)
        self.repo = Path(handle.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Synthetic QA")
        self.git("config", "user.email", "synthetic@example.invalid")
        (self.repo / "app.py").write_text("x=1\n", encoding="utf-8")
        self.git("add", "--", "app.py")
        self.git("commit", "-qm", "base")
        (self.repo / "app.py").write_text(
            "x=1\nimport subprocess\nsubprocess.run('echo ok', shell=True)\n",
            encoding="utf-8",
        )
        self.git("add", "--", "app.py")
        self.git("commit", "-qm", "candidate")
        self.packet = prepare_packet(self.repo, "HEAD~1", "HEAD")
        self.record = {
            "base_sha": self.packet.base_sha,
            "head_sha": self.packet.head_sha,
            "diff_sha256": self.packet.diff_sha256,
            "role": "independent",
            "findings": [{
                "path": "app.py", "line": 3, "severity": "medium",
                "category": "security", "summary": "Potential command injection",
                "rationale": "shell=True may interpret user-provided arguments",
            }],
        }

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.repo), *args],
            check=True, capture_output=True, timeout=15,
        ).stdout

    def validate(self, data=None, policy=None):
        return validate_agent_findings(
            self.repo, "HEAD~1", "HEAD", self.record if data is None else data,
            policy,
        )

    def test_valid_host_hypothesis_is_grounded_not_certified(self):
        before = self.git("status", "--porcelain")
        result = self.validate()
        self.assertEqual(result["accepted_count"], 1)
        self.assertEqual(result["rejected_count"], 0)
        self.assertEqual(result["findings"][0]["verification_status"], "unverified")
        self.assertFalse(result["semantic_correctness_verified"])
        self.assertFalse(result["model_invoked_by_reviewer"])
        self.assertFalse(result["source_uploaded_by_reviewer"])
        self.assertFalse(result["role_isolation_verified"])
        self.assertFalse(result["review_accepted"])
        self.assertFalse(result["merge_authorized"])
        self.assertEqual(self.git("status", "--porcelain"), before)

    def test_fabricated_source_locations_are_rejected(self):
        for path, line in [("app.py", 200), ("../secret.py", 3), ("fake.py", 3),
                           ("app.py", True)]:
            with self.subTest(path=path, line=line):
                record = json.loads(json.dumps(self.record))
                record["findings"][0]["path"] = path
                record["findings"][0]["line"] = line
                result = self.validate(record)
                self.assertEqual(result["accepted_count"], 0)
                self.assertEqual(result["rejected_count"], 1)
                self.assertFalse(result["review_accepted"])

    def test_empty_findings_do_not_approve(self):
        record = dict(self.record, findings=[])
        result = self.validate(record)
        self.assertEqual(result["status"], "NO_GROUNDED_HOST_HYPOTHESES_UNVERIFIED")
        self.assertEqual(result["accepted_count"], 0)
        self.assertFalse(result["semantic_correctness_verified"])

    def test_fails_closed_on_stale_or_mismatched_git(self):
        for field, replacement in [
            ("base_sha", "0" * 40),
            ("head_sha", "f" * 40),
            ("diff_sha256", "1" * 64),
        ]:
            with self.subTest(field=field):
                record = dict(self.record, **{field: replacement})
                with self.assertRaisesRegex(AgentReviewError, "STALE_OR_MISMATCHED_AGENT_REVIEW"):
                    self.validate(record)

    def test_invalid_report_shape_rejected_without_text_leak(self):
        for record in (
            {},
            {**self.record, "role": "system"},
            {**self.record, "extra_secret_field": "private-marker-xyz"},
            {**self.record, "findings": "bad"},
            {**self.record, "findings": [{}] * 11},
            {**self.record, "diff_sha256": "not-a-digest"},
        ):
            with self.subTest(kind=str(type(record))):
                with self.assertRaises(AgentReviewError) as captured:
                    self.validate(record)
                self.assertNotIn("private-marker", str(captured.exception))
                self.assertNotIn("app.py", str(captured.exception))

    def test_deeply_nested_findings_record_is_rejected_safely(self):
        nested: dict[str, object] = {}
        cursor = nested
        for _ in range(10_000):
            child: dict[str, object] = {}
            cursor["x"] = child
            cursor = child
        record = dict(self.record, findings=[nested])
        # Older CPython raises RecursionError -> INVALID_AGENT_REVIEW_RECORD; 3.14.11+ serializes it -> AGENT_REVIEW_TOO_LARGE.
        with self.assertRaisesRegex(AgentReviewError, r"^(INVALID_AGENT_REVIEW_RECORD|AGENT_REVIEW_TOO_LARGE)$"):
            self.validate(record)

    def test_criterion_omission_needs_real_explicit_reference(self):
        policy = TaskPolicy((), (), ("Add a test for empty input",), ("Naming style",))
        packet = prepare_packet(self.repo, "HEAD~1", "HEAD", policy)
        record = dict(self.record, diff_sha256=packet.diff_sha256, findings=[{
            "path": None, "line": None, "reference": "C1",
            "severity": "medium", "category": "testing",
            "summary": "No empty-input test", "rationale": "Acceptance criterion needs a test",
        }])
        result = self.validate(record, policy)
        self.assertEqual(result["accepted_count"], 1)
        self.assertEqual(result["findings"][0]["basis"], "specification")
        bad = json.loads(json.dumps(record))
        del bad["findings"][0]["reference"]
        self.assertEqual(self.validate(bad, policy)["accepted_count"], 0)

    def test_text_secret_redaction_does_not_echo_code(self):
        record = json.loads(json.dumps(self.record))
        record["findings"][0]["summary"] = "Token sk-" + "x"*25
        result = self.validate(record)
        self.assertEqual(result["accepted_count"], 1)
        self.assertNotIn("sk-" + "x"*25, json.dumps(result))
        self.assertNotIn("subprocess.run('echo ok'", json.dumps(result))

    def test_cli_uses_exact_payload_and_nonzero_exit_for_rejected(self):
        file = self.repo / "agent-report.json"
        file.write_text(json.dumps(self.record), encoding="utf-8")
        stdout = io.StringIO()
        args = ["validate-agent-findings", "--repo", str(self.repo),
                "--base", "HEAD~1", "--head", "HEAD", "--agent-report", str(file)]
        with redirect_stdout(stdout):
            self.assertEqual(main(args), 0)
        self.assertEqual(json.loads(stdout.getvalue())["accepted_count"], 1)
        bad = json.loads(json.dumps(self.record))
        bad["findings"][0]["line"] = 999
        file.write_text(json.dumps(bad), encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(args), 4)

    def test_mcp_call_uses_host_payload_without_model_calls(self):
        req = {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {
            "name": "code_review_validate_agent_findings",
            "arguments": {"base": "HEAD~1", "head": "HEAD", "review_report": self.record},
        }}
        result = dispatch(req, self.repo)["result"]
        self.assertFalse(result["isError"])
        self.assertEqual(result["structuredContent"]["accepted_count"], 1)
        self.assertFalse(result["structuredContent"]["merge_authorized"])
        req["params"]["arguments"]["repo"] = ".."
        denied = dispatch(req, self.repo)["result"]
        self.assertTrue(denied["isError"])
        self.assertEqual(denied["structuredContent"]["error_code"], "OUTSIDE_ALLOWED_ROOT")


if __name__ == "__main__":
    unittest.main()
