"""No-network tests for CI triage, coding-agent handoff and fix recheck."""
from __future__ import annotations
import json
from contextlib import redirect_stdout
from io import StringIO
import subprocess
import tempfile
import unittest
from pathlib import Path

from reviewer.ci_recovery import diagnose_ci, diagnose_ci_file
from reviewer.cli import main
from reviewer.fix_cycle import FixCycleError, plan_repairs, recheck_fixes
from reviewer.engine import review


class CIRecoveryTests(unittest.TestCase):
    def test_no_step_failure_not_mistaken_for_code_defect(self):
        r = diagnose_ci({"status": "completed", "conclusion": "failure", "steps": None})
        self.assertEqual(r["category"], "NO_JOB_STEP_EVIDENCE")
        self.assertFalse(r["repair_candidate"])
        self.assertFalse(r["root_cause_verified"])

    def test_failed_step_without_logs_stays_unclassified(self):
        r = diagnose_ci({"conclusion": "failure", "steps": [{"name": "tests", "conclusion": "failure"}]})
        self.assertEqual(r["category"], "UNCLASSIFIED_FAILURE")

    def test_test_failure_requires_separate_permission(self):
        r = diagnose_ci({"conclusion": "failure", "steps": [
            {"name": "tests", "conclusion": "failure", "log_excerpt": "AssertionError: 1 != 2"}
        ]})
        self.assertEqual(r["category"], "TEST")
        self.assertTrue(r["repair_candidate"])
        self.assertFalse(r["repair_authorized"])

    def test_runner_error_takes_priority(self):
        r = diagnose_ci({"conclusion": "failure", "log_excerpt": "runner unavailable and tests failed"})
        self.assertEqual(r["category"], "RUNNER_OR_BILLING")

    def test_untrusted_logs_never_leak(self):
        r = diagnose_ci({"conclusion": "failure", "log_excerpt": "sk-secretABC Permission denied on repo"})
        self.assertNotIn("sk-secretABC", json.dumps(r))

    def test_success_not_a_release_approval(self):
        r = diagnose_ci({"conclusion": "success"})
        self.assertEqual(r["category"], "JOB_SUCCESS_ONLY")
        self.assertFalse(r["root_cause_verified"])

    def test_queued_not_failed(self):
        self.assertEqual(diagnose_ci({"status": "queued", "conclusion": None})["category"], "STILL_RUNNING")

    def test_invalid_evidence_fails_closed(self):
        for invalid in (None, [], {"steps": "none"}, {"conclusion": "false"},
                        {"steps": [{"log_excerpt": 123}]}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                diagnose_ci(invalid)

    def test_local_file_has_digest(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ci.json"
            path.write_text('{"conclusion":"failure","steps":null}')
            r = diagnose_ci_file(path)
            self.assertEqual(len(r["input_sha256"]), 64)
            self.assertEqual(r["category"], "NO_JOB_STEP_EVIDENCE")


class RepairCycleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name)
        self.git("init", "-q")
        self.git("config", "user.email", "fixture@example.com")
        self.git("config", "user.name", "Fixture")
        (self.repo / "app.py").write_text("x=1\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        (self.repo / "app.py").write_text("x=1\nrun('date', shell=True)\n")
        self.git("add", ".")
        self.git("commit", "-qm", "bug")
        self.report = review(self.repo, "HEAD~1", "HEAD")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args], check=True,
                              capture_output=True).stdout

    def test_actionable_plan_without_write_authority(self):
        r = plan_repairs(self.report)
        self.assertEqual(r["state"], "READY_FOR_AUTHORIZED_AGENT")
        self.assertEqual(r["tasks"][0]["rule_id"], "PY001")
        self.assertFalse(r["writes_authorized"])
        self.assertFalse(r["agent_executed"])

    def test_retry_exhaustion_escalates(self):
        self.assertEqual(plan_repairs(self.report, attempt=2)["state"], "ESCALATE_TO_HUMAN")

    def test_source_summary_not_echoed(self):
        copy = json.loads(json.dumps(self.report))
        copy["findings"][0]["summary"] = "sk-SENSITIVETOKEN1234567890123456789"
        self.assertNotIn("sk-SENSITIVE", json.dumps(plan_repairs(copy)))

    def test_unchanged_code_still_has_issue(self):
        r = recheck_fixes(self.repo, self.report, "HEAD")
        self.assertEqual(r["state"], "NEEDS_FIX")
        self.assertEqual(r["checks"][0]["status"], "STILL_DETECTED")
        self.assertFalse(r["fix_verified"])

    def test_provider_token_remains_still_detected_on_recheck(self):
        tokens = [
            "github_pat_" + "A1b2" * 6,
            "ghp_" + "C3d4" * 6,
            "sk-" + "E5f6" * 6,
        ]
        for index, token in enumerate(tokens):
            with self.subTest(prefix=token.split("_", 1)[0][:4]):
                base = self.git("rev-parse", "HEAD").decode().strip()
                target = self.repo / f"cfg_{index}.env"
                target.write_text(f"TOKEN={token}\n", encoding="utf-8")
                self.git("add", target.name)
                self.git("commit", "-qm", f"add token {index}")
                report = review(self.repo, base, "HEAD")
                self.assertEqual(report["findings"][0]["rule_id"], "SEC001")
                self.assertNotIn(token, json.dumps(report))
                recheck = recheck_fixes(self.repo, report, "HEAD")
                self.assertEqual(recheck["state"], "NEEDS_FIX")
                self.assertEqual(recheck["checks"][0]["status"], "STILL_DETECTED")
                self.assertNotIn(token, json.dumps(recheck))
                target.write_text("TOKEN=\n", encoding="utf-8")
                self.git("add", target.name)
                self.git("commit", "-qm", f"remove token {index}")
                cleared = recheck_fixes(self.repo, report, "HEAD")
                self.assertEqual(cleared["state"], "NEEDS_VERIFICATION")
                self.assertEqual(cleared["checks"][0]["status"], "NOT_DETECTED_NEEDS_TESTS")

    def test_changed_code_is_not_certified(self):
        (self.repo / "app.py").write_text("x=1\nrun(['date'])\n")
        self.git("add", ".")
        self.git("commit", "-qm", "fix")
        r = recheck_fixes(self.repo, self.report, "HEAD")
        self.assertEqual(r["checks"][0]["status"], "NOT_DETECTED_NEEDS_TESTS")
        self.assertEqual(r["state"], "NEEDS_VERIFICATION")
        self.assertFalse(r["tests_run"])

    def test_fix_recheck_reports_matching_behavior_evidence_as_caller_reported(self):
        issue = plan_repairs(self.report)["tasks"][0]["issue_id"]
        (self.repo / "app.py").write_text("x=1\nrun(['date'])\n")
        self.git("add", ".")
        self.git("commit", "-qm", "fix")
        candidate = self.git("rev-parse", "HEAD").decode().strip()
        evidence = {
            "issue_id": issue,
            "check_sha256": "f" * 64,
            "baseline": {"head_sha": self.report["head_sha"], "outcome": "SYMPTOM_OBSERVED"},
            "candidate": {"head_sha": candidate, "outcome": "SYMPTOM_ABSENT"},
        }
        result = recheck_fixes(self.repo, self.report, "HEAD", behavior_evidence=[evidence])
        self.assertEqual(result["checks"][0]["behavior_status"], "CALLER_REPORTED_CHANGE")
        self.assertEqual(result["checks"][0]["check_sha256"], "f" * 64)
        self.assertEqual(result["checks"][0]["status"], "NOT_DETECTED_NEEDS_TESTS")
        self.assertFalse(result["fix_verified"])
        self.assertFalse(result["tests_run"])
        self.assertFalse(result["merge_authorized"])
        report_file = self.repo / "review.json"
        evidence_file = self.repo / "checks.json"
        report_file.write_text(json.dumps(self.report), encoding="utf-8")
        evidence_file.write_text(json.dumps({"checks": [evidence]}), encoding="utf-8")
        output = StringIO()
        with redirect_stdout(output):
            code = main(["fix-recheck", "--repo", str(self.repo), "--review", str(report_file),
                         "--behavior-evidence", str(evidence_file)])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.getvalue()), result)
        blocked = dict(evidence, candidate={"head_sha": candidate, "outcome": "BLOCKED"})
        result = recheck_fixes(self.repo, self.report, "HEAD", behavior_evidence=[blocked])
        self.assertEqual(result["checks"][0]["behavior_status"], "INCONCLUSIVE")
        with self.assertRaisesRegex(FixCycleError, "BEHAVIOR_HEAD_MISMATCH"):
            recheck_fixes(self.repo, self.report, "HEAD", behavior_evidence=[
                dict(evidence, candidate={"head_sha": self.report["head_sha"], "outcome": "SYMPTOM_ABSENT"})
            ])
        with self.assertRaisesRegex(FixCycleError, "INVALID_BEHAVIOR_ISSUE"):
            recheck_fixes(self.repo, self.report, "HEAD", behavior_evidence=[evidence, evidence])
        with self.assertRaisesRegex(FixCycleError, "INVALID_BEHAVIOR_RECORD"):
            recheck_fixes(self.repo, self.report, "HEAD", behavior_evidence=[dict(evidence, command="untrusted")])

    def test_diverged_branch_is_rejected(self):
        self.git("checkout", "-q", "-b", "other", "HEAD~1")
        (self.repo / "app.py").write_text("x=7\n")
        self.git("add", ".")
        self.git("commit", "-qm", "diverged")
        with self.assertRaisesRegex(FixCycleError, "NEW_HEAD_NOT_DESCENDANT"):
            recheck_fixes(self.repo, self.report, "HEAD")

    def test_path_traversal_is_rejected(self):
        report = json.loads(json.dumps(self.report))
        report["findings"][0]["path"] = "../../private"
        with self.assertRaisesRegex(FixCycleError, "UNSAFE_FINDING_PATH"):
            plan_repairs(report)

    def test_unknown_rule_not_run_as_instruction(self):
        report = json.loads(json.dumps(self.report))
        report["findings"][0]["rule_id"] = "EXEC_THIS"
        with self.assertRaisesRegex(FixCycleError, "UNSUPPORTED_REVIEW_FINDING"):
            plan_repairs(report)

    def test_max_attempts_bounded(self):
        with self.assertRaises(FixCycleError):
            plan_repairs(self.report, attempt=9)


if __name__ == "__main__":
    unittest.main()
