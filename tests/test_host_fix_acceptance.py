"""Disposable host-executed fix-cycle acceptance; the reviewer remains read-only.

The fixture never spawns a shell: subprocess.run is mocked while the host
independently checks the original and repaired implementations.
"""
from __future__ import annotations

import hashlib
import inspect
import subprocess
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from reviewer.engine import review
from reviewer.fix_cycle import plan_repairs, recheck_fixes

BUGGY = '''import subprocess
def echo_input(value):
    return subprocess.run(f"echo {value}", shell=True)
'''

REPAIRED = '''import subprocess
def echo_input(value):
    return subprocess.run(["echo", value], check=True)
'''


def _host_behavior_check(source: str) -> bool:
    """Inspect actual call arguments under a mock, never invoking shell."""
    module = types.ModuleType("disposable_fixture")
    exec(compile(source, "disposable_fixture/app.py", "exec"), module.__dict__)
    with patch.object(subprocess, "run") as fake_run:
        module.echo_input("one && two")
    positional, keywords = fake_run.call_args
    return (
        fake_run.call_count == 1
        and positional == (["echo", "one && two"],)
        and keywords.get("shell") is not True
        and keywords.get("check") is True
    )


class HostFixCycleAcceptanceTests(unittest.TestCase):
    def test_detect_plan_host_repair_test_and_conservative_recheck(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)

            def git(*args: str) -> str:
                return subprocess.run(
                    ["git", "-C", str(repo), *args],
                    check=True, capture_output=True, text=True, timeout=20,
                ).stdout.strip()

            git("init", "-q")
            git("config", "user.name", "Disposable QA")
            git("config", "user.email", "qa@example.invalid")
            app = repo / "app.py"
            app.write_text("import subprocess\n", encoding="utf-8")
            git("add", "--", "app.py")
            git("commit", "-qm", "base")
            app.write_text(BUGGY, encoding="utf-8")
            git("add", "--", "app.py")
            git("commit", "-qm", "unsafe shell call")
            original = git("rev-parse", "HEAD")

            report = review(repo, "HEAD~1", "HEAD")
            self.assertIn("PY001", {f["rule_id"] for f in report["findings"]})
            plan = plan_repairs(report)
            self.assertEqual(plan["state"], "READY_FOR_AUTHORIZED_AGENT")
            self.assertFalse(plan["writes_authorized"])
            issue = next(t["issue_id"] for t in plan["tasks"] if t["rule_id"] == "PY001")

            # A separately authorized host observes a failing behavior check.
            self.assertFalse(_host_behavior_check(app.read_text(encoding="utf-8")))

            # The host, NOT the reviewer, changes only a disposable fixture.
            app.write_text(REPAIRED, encoding="utf-8")
            git("add", "--", "app.py")
            git("commit", "-qm", "replace shell call with argument vector")
            candidate = git("rev-parse", "HEAD")
            self.assertTrue(_host_behavior_check(app.read_text(encoding="utf-8")))

            evidence = [{
                "issue_id": issue,
                "check_sha256": hashlib.sha256(
                    inspect.getsource(_host_behavior_check).encode("utf-8")
                ).hexdigest(),
                "baseline": {"head_sha": original, "outcome": "SYMPTOM_OBSERVED"},
                "candidate": {"head_sha": candidate, "outcome": "SYMPTOM_ABSENT"},
            }]
            recheck = recheck_fixes(repo, report, candidate, behavior_evidence=evidence)
            finding = next(c for c in recheck["checks"] if c["issue_id"] == issue)
            self.assertEqual(finding["status"], "NOT_DETECTED_NEEDS_TESTS")
            self.assertEqual(finding["behavior_status"], "CALLER_REPORTED_CHANGE")
            self.assertEqual(recheck["state"], "NEEDS_VERIFICATION")
            self.assertFalse(recheck["fix_verified"])
            self.assertFalse(recheck["tests_run"])
            self.assertFalse(recheck["merge_authorized"])
            self.assertEqual(git("status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
