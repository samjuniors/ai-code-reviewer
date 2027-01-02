"""MCP stdio protocol and permissions: disposable Git fixtures, no network/model."""
from __future__ import annotations

import io
import json
import os
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from reviewer.mcp_server import MAX_REQUEST_BYTES, dispatch, serve


class MCPInteropTests(unittest.TestCase):
    def setUp(self):
        handle = tempfile.TemporaryDirectory()
        self.addCleanup(handle.cleanup)
        self.root = Path(handle.name)
        self.project = self.root / "project"
        self.project.mkdir()
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test")
        (self.project / "app.py").write_text("x=1\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        (self.project / "app.py").write_text(
            "x=1\nimport subprocess\nsubprocess.run('x', shell=True)\n", encoding="utf-8"
        )
        self.git("add", ".")
        self.git("commit", "-qm", "head")

    def git(self, *args: str) -> bytes:
        return subprocess.run(
            ["git", "-C", str(self.project), *args],
            check=True, capture_output=True,
        ).stdout

    def call(self, method, params=None, identifier=2):
        return dispatch({"jsonrpc": "2.0", "id": identifier, "method": method,
                         "params": params or {}}, self.root)

    def tool(self, name, **kwargs):
        return self.call("tools/call", {
            "name": name,
            "arguments": {"repo": "project", "base": "HEAD~1", "head": "HEAD", **kwargs},
        })["result"]

    def test_initialize_negotiation(self):
        result = self.call("initialize", {"protocolVersion": "2025-11-25"})["result"]
        self.assertEqual(result["protocolVersion"], "2025-11-25")
        self.assertEqual(result["capabilities"]["tools"]["listChanged"], False)
        self.assertIn("code-reviewer", result["serverInfo"]["name"])

    def test_legacy_client_fallback(self):
        version = self.call("initialize", {"protocolVersion": "2026-07-28"})["result"]
        self.assertEqual(version["protocolVersion"], "2025-11-25")
        self.assertEqual(self.call("server/discover")["error"]["code"], -32601)

    def test_tools_have_no_write_or_live_model_tools(self):
        tools = self.call("tools/list")["result"]["tools"]
        self.assertEqual({x["name"] for x in tools}, {
            "code_review_static", "code_review_plan_ai", "code_review_orbit_gate",
            "code_review_fix_plan", "code_review_fix_recheck", "code_review_ci_triage",
            "code_review_worktree", "code_review_validate_agent_findings",
        })
        self.assertTrue(all(x["annotations"]["readOnlyHint"] for x in tools))
        self.assertTrue(all(not x["annotations"]["openWorldHint"] for x in tools))
        self.assertEqual(self.call("ping")["result"], {})

    def test_static_review_reports_but_does_not_modify(self):
        old = self.git("status", "--porcelain")
        out = self.tool("code_review_static")
        self.assertFalse(out["isError"])
        self.assertEqual(out["structuredContent"]["status"], "COMPLETED")
        self.assertIn("PY001", {v["rule_id"] for v in out["structuredContent"]["findings"]})
        self.assertEqual(old, self.git("status", "--porcelain"))
        self.assertEqual(json.loads(out["content"][0]["text"]), out["structuredContent"])

    def test_ai_plan_without_sending_diff(self):
        out = self.tool("code_review_plan_ai", mode="paired")
        self.assertFalse(out["isError"])
        report = out["structuredContent"]
        self.assertEqual(report["status"], "PLAN_ONLY")
        self.assertEqual(report["roles"], ["contextual", "independent"])
        self.assertEqual(report["model_calls"], 0)
        self.assertNotIn("shell=True", json.dumps(report))

    def test_orbit_gate_is_not_approval(self):
        out = self.tool("code_review_orbit_gate", task_id="synthetic-1")["structuredContent"]
        self.assertEqual(out["task_id"], "synthetic-1")
        self.assertEqual(out["status"], "NEEDS_HUMAN_REVIEW")
        self.assertFalse(out["review_accepted"])
        self.assertFalse(out["orbit_state_written"])
        self.assertFalse(out["merge_authorized"])
        self.assertFalse(out["acceptance_criteria_verified"])

    def test_worktree_review_has_no_commit_or_write_side_effect(self):
        (self.project / "app.py").write_text("x=1\nimport subprocess\nsubprocess.run('x', shell=True)\nrequests.get('u', verify=False)\n")
        before = self.git("status", "--porcelain")
        out = self.call("tools/call", {
            "name": "code_review_worktree",
            "arguments": {"repo": "project", "scope": "unstaged"},
        })["result"]
        self.assertFalse(out["isError"])
        self.assertEqual(out["structuredContent"]["scope"], "unstaged")
        self.assertIn("PY002", {x["rule_id"] for x in out["structuredContent"]["findings"]})
        self.assertEqual(self.git("status", "--porcelain"), before)

    def test_fix_plan_from_static_result_is_read_only(self):
        report = self.tool("code_review_static")["structuredContent"]
        out = self.call("tools/call", {
            "name": "code_review_fix_plan",
            "arguments": {"review_report": report},
        })["result"]
        self.assertFalse(out["isError"])
        self.assertEqual(out["structuredContent"]["state"], "READY_FOR_AUTHORIZED_AGENT")
        self.assertFalse(out["structuredContent"]["writes_authorized"])
        self.assertFalse(out["structuredContent"]["fix_applied"])

    def test_fix_recheck_does_not_certify(self):
        report = self.tool("code_review_static")["structuredContent"]
        out = self.call("tools/call", {
            "name": "code_review_fix_recheck",
            "arguments": {"repo": "project", "review_report": report, "new_head": "HEAD"},
        })["result"]
        self.assertFalse(out["isError"])
        self.assertEqual(out["structuredContent"]["state"], "NEEDS_FIX")
        self.assertFalse(out["structuredContent"]["fix_verified"])

    def test_fix_recheck_accepts_caller_observations_through_mcp(self):
        report = self.tool("code_review_static")["structuredContent"]
        from reviewer.fix_cycle import plan_repairs
        issue = plan_repairs(report)["tasks"][0]["issue_id"]
        head = report["head_sha"]
        out = self.call("tools/call", {
            "name": "code_review_fix_recheck",
            "arguments": {
                "repo": "project", "review_report": report, "new_head": head,
                "behavior_evidence": [{
                    "issue_id": issue, "check_sha256": "a" * 64,
                    "baseline": {"head_sha": head, "outcome": "SYMPTOM_OBSERVED"},
                    "candidate": {"head_sha": head, "outcome": "SYMPTOM_ABSENT"},
                }],
            },
        })["result"]
        self.assertFalse(out["isError"])
        self.assertEqual(out["structuredContent"]["checks"][0]["behavior_status"], "INCONCLUSIVE")
        self.assertFalse(out["structuredContent"]["tests_run"])

    def test_fix_recheck_rejects_outside_repository(self):
        report = self.tool("code_review_static")["structuredContent"]
        out = self.call("tools/call", {
            "name": "code_review_fix_recheck",
            "arguments": {"repo": "../../", "review_report": report, "new_head": "HEAD"},
        })["result"]
        self.assertTrue(out["isError"])
        self.assertEqual(out["structuredContent"]["error_code"], "OUTSIDE_ALLOWED_ROOT")

    def test_ci_triage_no_runner_steps(self):
        out = self.call("tools/call", {
            "name": "code_review_ci_triage",
            "arguments": {"ci_record": {"status": "completed", "conclusion": "failure", "steps": None}},
        })["result"]
        self.assertFalse(out["isError"])
        self.assertEqual(out["structuredContent"]["category"], "NO_JOB_STEP_EVIDENCE")
        self.assertFalse(out["structuredContent"]["repair_candidate"])
        self.assertFalse(out["structuredContent"]["repair_authorized"])

    def test_unknown_tool_fails_closed(self):
        out = self.tool("run_shell")
        self.assertTrue(out["isError"])
        self.assertEqual(out["structuredContent"]["error_code"], "UNKNOWN_TOOL")

    def test_invalid_revisions_do_not_echo_stderr(self):
        out = self.tool("code_review_static", base="MISSINGREV")
        self.assertTrue(out["isError"])
        self.assertEqual(out["structuredContent"]["error_code"], "GitReviewError")

    def test_blocked_reason_is_reported(self):
        out = self.tool("code_review_plan_ai", max_input_chars=100)
        self.assertTrue(out["isError"])
        self.assertEqual(out["structuredContent"]["error_code"], "diff_exceeds_budget")

    def test_grounding_accepts_diff_over_16k_chars_by_default(self):
        (self.project / "big.py").write_text("value = 1\n" * 3000, encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "big")
        plan = self.tool("code_review_plan_ai", mode="single")["structuredContent"]
        record = {
            "base_sha": plan["base_sha"], "head_sha": plan["head_sha"], "diff_sha256": plan["diff_sha256"],
            "role": "independent",
            "findings": [{"path": "big.py", "line": 2, "severity": "low", "category": "correctness",
                          "summary": "Repeated assignment", "rationale": "Value is reassigned."}],
        }
        out = self.tool("code_review_validate_agent_findings", review_report=record)
        self.assertEqual(out["structuredContent"]["accepted_count"], 1)

    def test_disallow_absolute_repo_outside_root(self):
        with tempfile.TemporaryDirectory() as foreign:
            out = self.tool("code_review_static", repo=foreign)
        self.assertTrue(out["isError"])
        self.assertEqual(out["structuredContent"]["error_code"], "OUTSIDE_ALLOWED_ROOT")

    def test_disallow_path_traversal(self):
        out = self.tool("code_review_plan_ai", repo="../../")
        self.assertTrue(out["isError"])
        self.assertEqual(out["structuredContent"]["error_code"], "OUTSIDE_ALLOWED_ROOT")

    def test_disallow_symlink_escape(self):
        with tempfile.TemporaryDirectory() as foreign:
            link = self.root / "foreign"
            try:
                link.symlink_to(foreign, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks not available to this test user")
            out = self.tool("code_review_static", repo="foreign")
            self.assertTrue(out["isError"])
            self.assertEqual(out["structuredContent"]["error_code"], "OUTSIDE_ALLOWED_ROOT")

    def test_reject_policy_outside_root(self):
        with tempfile.TemporaryDirectory() as foreign:
            policy = Path(foreign) / "plan.json"
            policy.write_text("{}")
            out = self.tool("code_review_static", policy=str(policy))
        self.assertTrue(out["isError"])
        self.assertEqual(out["structuredContent"]["error_code"], "OUTSIDE_ALLOWED_ROOT")

    def test_malformed_argument_types_block(self):
        for kwargs in ({"max_diff_bytes": True}, {"max_diff_bytes": 9999999},
                       {"head": "--output=/tmp/x"}, {"repo": []}):
            out = self.tool("code_review_static", **kwargs)
            self.assertTrue(out["isError"])

    def test_notification_has_no_response(self):
        request = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        self.assertIsNone(dispatch(request, self.root))

    def test_stdio_one_line_per_response(self):
        inputs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2025-11-25"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        ]
        source = io.BytesIO(("\n".join(json.dumps(o) for o in inputs) + "\n").encode())
        out = io.StringIO()
        serve(source, out, allowed_root=self.root)
        lines = out.getvalue().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertEqual([json.loads(l)["id"] for l in lines], [1, 2])

    def test_mcp_requires_explicit_allowed_root(self):
        # Never silently scope MCP access to a host's home/current directory.
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                serve(io.BytesIO(b""), io.StringIO())

    def test_stdio_rejects_oversized_message(self):
        source = io.BytesIO((b"x" * (MAX_REQUEST_BYTES + 1)) + b"\n")
        out = io.StringIO()
        serve(source, out, allowed_root=self.root)
        self.assertEqual(json.loads(out.getvalue())["error"]["message"], "Request too large")

    def test_stdio_rejects_deeply_nested_json_and_keeps_serving(self):
        deeply_nested = ("[" * 10_000 + "0" + "]" * 10_000 + "\n").encode()
        valid_ping = (json.dumps({"jsonrpc": "2.0", "id": 9, "method": "ping"}) + "\n").encode()
        source = io.BytesIO(deeply_nested + valid_ping)
        output = io.StringIO()

        serve(source, output, allowed_root=self.root)

        responses = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(len(responses), 2)
        # CPython versions differ on how deeply nested JSON is parsed; either rejection is safe.
        self.assertIn(responses[0]["error"]["message"], ("Parse error", "Invalid Request"))
        self.assertEqual(responses[1]["result"], {})


if __name__ == "__main__":
    unittest.main()
