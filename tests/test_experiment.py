"""Offline tests of the Elephant-Goldfish experimental review boundary."""
from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from reviewer.experiment import ExperimentBlocked, _parse_response, prepare_packet, run_experiment
from reviewer.policy import TaskPolicy


class FakeSession:
    def __init__(self, role, response, session_id):
        self.role = role
        self.response = response
        self.session_id = session_id
        self.calls = []

    def complete(self, *, system, prompt, max_output_chars):
        self.calls.append((system, prompt, max_output_chars))
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


class FakeBackend:
    def __init__(self, responses, destination="local", repeated=False):
        self.responses = responses
        self.destination = destination
        self.repeated = repeated
        self.sessions = []

    def new_session(self, role):
        session = FakeSession(role, self.responses[role], "reused" if self.repeated else f"session-{role}")
        self.sessions.append(session)
        return session


def finding(path="app.py", line=2, summary="Potential regression", rationale="Line changed"):
    return json.dumps({"findings": [{"path": path, "line": line, "severity": "high",
                                      "category": "correctness", "summary": summary,
                                      "rationale": rationale}]})


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        handle = tempfile.TemporaryDirectory()
        self.addCleanup(handle.cleanup)
        self.path = Path(handle.name)
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.test")
        self.git("config", "user.name", "Tester")
        (self.path / "app.py").write_text("x = 0\n")
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        (self.path / "app.py").write_text("x = 0\ny = 1\n")
        self.git("add", ".")
        self.git("commit", "-qm", "change")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.path), *args],
                              check=True, capture_output=True).stdout

    def packet(self):
        return prepare_packet(self.path, "HEAD~1", "HEAD",
                              TaskPolicy((), (), ("y must be defined",)))

    def test_plan_cli_makes_no_network_calls(self):
        from reviewer.cli import main
        from contextlib import redirect_stdout
        from io import StringIO
        stdout = StringIO()
        with redirect_stdout(stdout):
            code = main(["plan-ai", "--repo", str(self.path), "--mode", "paired"])
        self.assertEqual(code, 0)
        data = json.loads(stdout.getvalue())
        self.assertEqual(data["roles"], ["contextual", "independent"])
        self.assertEqual(data["model_calls"], 0)
        self.assertNotIn("+y = 1", stdout.getvalue())

    def test_packet_is_read_only_and_metadata_omits_source(self):
        prior = self.git("status", "--porcelain")
        packet = self.packet()
        result = packet.metadata("paired")
        self.assertEqual(result["status"], "PLAN_ONLY")
        self.assertEqual(result["model_calls"], 0)
        self.assertEqual(result["criteria_count"], 1)
        self.assertNotIn("+y = 1", json.dumps(result))
        self.assertNotIn("y must be defined", repr(packet))
        self.assertNotIn("+y = 1", repr(packet))
        self.assertEqual(prior, self.git("status", "--porcelain"))

    def test_paired_review_uses_separate_sessions(self):
        backend = FakeBackend({"contextual": finding(), "independent": finding(summary="Second opinion")})
        result = run_experiment(self.packet(), backend, mode="paired")
        self.assertEqual(result["status"], "COMPLETED")
        self.assertEqual(len(backend.sessions), 2)
        self.assertEqual(len(result["findings"]), 2)
        self.assertEqual({x["reviewer_role"] for x in result["findings"]}, {"contextual", "independent"})
        self.assertIn("NOT_VERIFIED", result["host_instruction_isolation"])
        self.assertTrue(all(len(s.calls) == 1 for s in backend.sessions))
        self.assertNotIn("Second opinion", backend.sessions[0].calls[0][1])

    def test_review_bases_reference_only_supplied_standards_and_criteria(self):
        policy_path = self.path / "review-policy.json"
        policy_path.write_text(json.dumps({
            "standards": ["CONTRIBUTING.md § Errors: report partial failures"],
            "acceptance_criteria": ["y must be defined"],
        }), encoding="utf-8")
        from reviewer.policy import load_policy
        packet = prepare_packet(self.path, "HEAD~1", "HEAD", load_policy(policy_path))
        entry = json.loads(finding())["findings"][0]
        response = {"findings": [
            dict(entry, reference="S1"),
            dict(entry, path=None, line=None, reference="C1"),
            dict(entry, reference="C2"),
            dict(entry, path=None, line=None, reference="S1"),
        ]}
        backend = FakeBackend({"contextual": json.dumps(response)})
        result = run_experiment(packet, backend, mode="single")
        self.assertEqual([(x["basis"], x["reference"]) for x in result["findings"]],
                         [("standards", "S1"), ("specification", "C1")])
        self.assertEqual(result["reviewers"][0]["rejected_entries"], 2)
        self.assertEqual(result["review_bases"]["specification"], "MODEL_REVIEW_UNVERIFIED")
        self.assertIn("S1: CONTRIBUTING.md", backend.sessions[0].calls[0][1])
        self.assertIn("C1: y must be defined", backend.sessions[0].calls[0][1])
        self.assertNotIn("CONTRIBUTING.md", json.dumps(packet.metadata("single")))

    def test_absent_sources_cannot_yield_source_backed_findings(self):
        packet = prepare_packet(self.path, "HEAD~1", "HEAD")
        entry = json.loads(finding())["findings"][0]
        backend = FakeBackend({"contextual": json.dumps({
            "findings": [dict(entry, reference="C1"), entry],
        })})
        result = run_experiment(packet, backend, mode="single")
        self.assertEqual(result["review_bases"], {"standards": "NO_SOURCE", "specification": "NO_SOURCE"})
        self.assertEqual([x["basis"] for x in result["findings"]], ["general"])

    def test_single_uses_one_session(self):
        backend = FakeBackend({"contextual": '{"findings": []}'})
        result = run_experiment(self.packet(), backend, mode="single")
        self.assertEqual(len(backend.sessions), 1)
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["status"], "COMPLETED")

    def test_external_without_permission_never_calls_backend(self):
        backend = FakeBackend({"contextual": finding()}, destination="external")
        with self.assertRaisesRegex(ExperimentBlocked, "external_code_upload_not_authorized"):
            run_experiment(self.packet(), backend, mode="single")
        self.assertEqual(backend.sessions, [])

    def test_external_explicit_permission_is_required(self):
        backend = FakeBackend({"contextual": finding()}, destination="external")
        result = run_experiment(self.packet(), backend, mode="single", allow_external_code=True)
        self.assertEqual(result["status"], "COMPLETED")
        self.assertEqual(len(backend.sessions), 1)

    def test_reused_session_fails_before_any_model_call(self):
        backend = FakeBackend({"contextual": finding(), "independent": finding()}, repeated=True)
        with self.assertRaisesRegex(ExperimentBlocked, "reviewer_session_not_unique"):
            run_experiment(self.packet(), backend)
        self.assertTrue(all(not x.calls for x in backend.sessions))

    def test_provider_exception_is_not_clean_review_or_secret_leak(self):
        backend = FakeBackend({"contextual": RuntimeError("sk-secret_in_exception"),
                               "independent": '{"findings": []}'})
        report = run_experiment(self.packet(), backend)
        self.assertEqual(report["status"], "PARTIAL")
        self.assertEqual(report["reviewers"][0]["status"], "FAILED")
        self.assertNotIn("sk-secret", json.dumps(report))

    def test_malformed_json_is_failed_not_zero_findings(self):
        backend = FakeBackend({"contextual": "not JSON"})
        report = run_experiment(self.packet(), backend, mode="single")
        self.assertEqual(report["status"], "FAILED")
        self.assertEqual(report["reviewers"][0]["status"], "FAILED")

    def test_hallucinated_path_and_line_are_rejected(self):
        backend = FakeBackend({"contextual": finding(path="unknown.py")})
        report = run_experiment(self.packet(), backend, mode="single")
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["reviewers"][0]["rejected_entries"], 1)

    def test_model_output_secret_is_redacted(self):
        backend = FakeBackend({"contextual": finding(summary="secret sk-ABCDEFGHIJKLMNOPQRSTUVWXYZ123456")})
        report = run_experiment(self.packet(), backend, mode="single")
        self.assertNotIn("sk-ABCDEFGHIJKLMNOPQRSTUVWXYZ", json.dumps(report))
        self.assertIn("[REDACTED_TOKEN]", report["findings"][0]["summary"])
        self.assertEqual(report["findings"][0]["verification_status"], "unverified")

    def test_known_input_secret_blocks_packet_creation(self):
        (self.path / "app.py").write_text(
            "x=0\n"
            "AWS='AKIA1234567890ABCDEF'\n"
            "GITHUB='github_pat_" + "A" * 25 + "'\n"
            "LEGACY_GITHUB='ghp_" + "B" * 30 + "'\n"
            "OPENAI='sk-proj-" + "C" * 24 + "'\n"
        )
        self.git("add", ".")
        self.git("commit", "-qm", "credential")
        with self.assertRaisesRegex(ExperimentBlocked, "detected_sensitive_material"):
            prepare_packet(self.path, "HEAD~1", "HEAD")

    def test_input_budget_rejects_large_diff(self):
        (self.path / "app.py").write_text("x=0\n" + "y"*400+"\n")
        self.git("add", ".")
        self.git("commit", "-qm", "larger")
        with self.assertRaises(ExperimentBlocked):
            prepare_packet(self.path, "HEAD~1", "HEAD", max_chars=100)

    def test_model_output_budget_fails_closed(self):
        backend = FakeBackend({"contextual": '{"findings":[]}' + ' '*300})
        result = run_experiment(self.packet(), backend, mode="single", max_output_chars=100)
        self.assertEqual(result["status"], "FAILED")

    def test_deeply_nested_model_json_is_sanitized(self):
        raw = "[" * 10_000 + "0" + "]" * 10_000
        # CPython 3.14 parses deeper JSON without RecursionError and rejects the non-dict shape.
        with self.assertRaisesRegex(ValueError, r"^(invalid_model_response_json|invalid_model_response_shape)$"):
            _parse_response(raw, self.packet(), "contextual")

        nested_finding = '{"findings":[' + "[" * 10_000 + "0" + "]" * 10_000 + "]}"
        try:
            kept, rejected = _parse_response(nested_finding, self.packet(), "contextual")
        except ValueError as exc:
            self.assertEqual(str(exc), "invalid_model_response_json")
        else:
            self.assertEqual(kept, [])
            self.assertEqual(rejected, 1)


if __name__ == "__main__":
    unittest.main()
