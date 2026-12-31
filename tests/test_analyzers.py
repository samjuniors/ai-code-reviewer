"""Offline unit tests for opt-in external static analyzer wrappers and integration."""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from reviewer import analyzers, cli
from reviewer.ai_reviewer import format_ai_review_markdown, run_ai_review
from reviewer.context_builder import build_review_context


def _git(repo: Path, *args: str) -> str:
    env = os.environ.copy()
    env.update(
        GIT_AUTHOR_NAME="Test",
        GIT_AUTHOR_EMAIL="test@example.com",
        GIT_COMMITTER_NAME="Test",
        GIT_COMMITTER_EMAIL="test@example.com",
    )
    return subprocess.check_output(["git", *args], cwd=repo, env=env, text=True).strip()


class _FakeClient:
    provider_name = "fake"
    model = "fake-1"
    destination = "external"

    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.prompts: list[str] = []

    def complete(self, *, system: str, prompt: str, max_output_chars: int) -> str:
        self.prompts.append(prompt)
        return self._responses.pop(0)


class AnalyzerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        _git(self.repo, "init", "-b", "main")
        (self.repo / "app.py").write_text("x = 1\n", encoding="utf-8")
        (self.repo / "util.ts").write_text("export const a = 1;\n", encoding="utf-8")
        (self.repo / "svc.go").write_text("package main\nfunc f() {}\n", encoding="utf-8")
        _git(self.repo, "add", ".")
        _git(self.repo, "commit", "-m", "base")
        self.base = _git(self.repo, "rev-parse", "HEAD")

        # Introduce modified lines in worktree + commit
        (self.repo / "app.py").write_text("x = 1\nprint(undefined_var)\n", encoding="utf-8")
        (self.repo / "util.ts").write_text("export const a = 1;\nconst b: number = 'no';\n", encoding="utf-8")
        (self.repo / "svc.go").write_text('package main\nimport "fmt"\nfunc f() { fmt.Printf("%d", "x") }\n', encoding="utf-8")

    def test_parse_analyzer_selection_handles_aliases_and_errors(self) -> None:
        self.assertEqual(analyzers.parse_analyzer_selection(None), ())
        self.assertEqual(analyzers.parse_analyzer_selection("none"), ())
        self.assertEqual(analyzers.parse_analyzer_selection("auto"), analyzers.SUPPORTED_ANALYZERS)
        self.assertEqual(
            analyzers.parse_analyzer_selection("ruff, go-vet, ruff, govet"),
            ("ruff", "go_vet"),
        )
        with self.assertRaises(analyzers.AnalyzerError):
            analyzers.parse_analyzer_selection("ruff,unknown_tool")

    def test_missing_binary_reports_not_installed(self) -> None:
        results, findings = analyzers.run_analyzers(
            self.repo,
            ("app.py",),
            frozenset({("app.py", 2)}),
            ("ruff", "bandit", "gitleaks"),
            which_fn=lambda _name: None,
        )
        self.assertEqual(findings, ())
        self.assertEqual([r["status"] for r in results], ["NOT_INSTALLED", "NOT_INSTALLED", "NOT_INSTALLED"])

    def test_repo_trust_analyzers_require_explicit_opt_in(self) -> None:
        called = False

        def fake_runner(*_args):
            nonlocal called
            called = True
            return 0, b"", b"", False

        results, findings = analyzers.run_analyzers(
            self.repo,
            ("app.py", "util.ts", "svc.go"),
            frozenset({("app.py", 2)}),
            ("mypy", "eslint", "tsc", "go_vet"),
            allow_repo_tools=False,
            which_fn=lambda name: f"/usr/bin/{name}",
            runner_fn=fake_runner,
        )
        self.assertFalse(called)
        self.assertEqual(findings, ())
        self.assertTrue(all(r["status"] == "SKIPPED_REQUIRES_TRUST" for r in results))

    def test_semgrep_requires_local_config_and_disables_metrics(self) -> None:
        results, _ = analyzers.run_analyzers(
            self.repo,
            ("app.py",),
            frozenset({("app.py", 2)}),
            ("semgrep",),
            which_fn=lambda _name: "/usr/bin/semgrep",
        )
        self.assertEqual(results[0]["status"], "SKIPPED_NO_CONFIG")

        cfg = self.repo / "rules.yml"
        cfg.write_text("rules: []\n", encoding="utf-8")
        seen_cmds: list[list[str]] = []

        def fake_runner(cmd, _cwd, _timeout, _max_bytes):
            seen_cmds.append(cmd)
            payload = {
                "results": [
                    {
                        "check_id": "C.Users.someone.rules.avoid-eval",
                        "path": str(self.repo / "app.py"),
                        "start": {"line": 2},
                        "extra": {"severity": "ERROR", "message": "Avoid eval"},
                    }
                ]
            }
            return 0, json.dumps(payload).encode("utf-8"), b"", False

        results, findings = analyzers.run_analyzers(
            self.repo,
            ("app.py",),
            frozenset({("app.py", 2)}),
            ("semgrep",),
            semgrep_config=cfg,
            which_fn=lambda _name: "/usr/bin/semgrep",
            runner_fn=fake_runner,
        )
        self.assertEqual(results[0]["status"], "COMPLETED")
        self.assertIn("--metrics=off", seen_cmds[0])
        self.assertIn("--disable-version-check", seen_cmds[0])
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["rule_id"], "avoid-eval")
        self.assertEqual(findings[0]["severity"], "high")
        self.assertTrue(findings[0]["in_diff"])

    def test_ruff_isolated_and_diff_line_tagging(self) -> None:
        seen_cmds: list[list[str]] = []

        def fake_runner(cmd, _cwd, _timeout, _max_bytes):
            seen_cmds.append(cmd)
            payload = [
                {
                    "code": "F821",
                    "filename": str(self.repo / "app.py"),
                    "location": {"row": 2},
                    "message": "Undefined name `undefined_var`",
                },
                {
                    "code": "E501",
                    "filename": str(self.repo / "app.py"),
                    "location": {"row": 1},
                    "message": "Line too long",
                },
                {
                    "code": "F401",
                    "filename": str(self.repo / "unrelated.py"),
                    "location": {"row": 1},
                    "message": "Should be ignored because file is not changed",
                },
            ]
            return 1, json.dumps(payload).encode("utf-8"), b"", False

        results, findings = analyzers.run_analyzers(
            self.repo,
            ("app.py",),
            frozenset({("app.py", 2)}),
            ("ruff",),
            which_fn=lambda _name: "/usr/bin/ruff",
            runner_fn=fake_runner,
        )
        self.assertIn("--isolated", seen_cmds[0])
        self.assertIn("--no-fix", seen_cmds[0])
        self.assertIn("--no-cache", seen_cmds[0])
        self.assertEqual(results[0]["status"], "COMPLETED")
        self.assertEqual(results[0]["findings_count"], 2)
        self.assertEqual(results[0]["in_diff_count"], 1)
        # In-diff finding is sorted first.
        self.assertEqual(findings[0]["rule_id"], "F821")
        self.assertTrue(findings[0]["in_diff"])
        self.assertEqual(findings[0]["severity"], "high")
        self.assertFalse(findings[1]["in_diff"])

    def test_bandit_eslint_mypy_tsc_and_go_vet_parsers(self) -> None:
        def fake_runner(cmd, _cwd, _timeout, _max_bytes):
            name = Path(cmd[0]).name
            if name == "bandit":
                return (
                    0,
                    json.dumps(
                        {
                            "results": [
                                {
                                    "filename": str(self.repo / "app.py"),
                                    "line_number": 2,
                                    "issue_severity": "HIGH",
                                    "test_id": "B602",
                                    "issue_text": "subprocess with shell=True",
                                }
                            ]
                        }
                    ).encode("utf-8"),
                    b"",
                    False,
                )
            if name == "mypy":
                out = f"{self.repo / 'app.py'}:2: error: Name \"undefined_var\" is not defined  [name-defined]\n"
                return 1, out.encode("utf-8"), b"", False
            if name == "eslint":
                return (
                    1,
                    json.dumps(
                        [
                            {
                                "filePath": str(self.repo / "util.ts"),
                                "messages": [
                                    {"line": 2, "severity": 2, "ruleId": "no-unused-vars", "message": "Unused var b"}
                                ],
                            }
                        ]
                    ).encode("utf-8"),
                    b"",
                    False,
                )
            if name == "tsc":
                out = "util.ts(2,7): error TS2322: Type 'string' is not assignable to type 'number'.\n"
                return 2, out.encode("utf-8"), b"", False
            if name == "go":
                # Go writes -json output to stderr with a `# pkg` preamble line.
                err = (
                    "# example.com/t\n"
                    + json.dumps(
                        {
                            "example.com/t": {
                                "printf": [
                                    {
                                        "posn": str(self.repo / "svc.go") + ":3:12",
                                        "message": 'fmt.Printf format %d has arg "x" of wrong type string',
                                    }
                                ]
                            }
                        }
                    )
                    + "\n"
                )
                return 0, b"", err.encode("utf-8"), False
            return 0, b"", b"", False

        results, findings = analyzers.run_analyzers(
            self.repo,
            ("app.py", "util.ts", "svc.go"),
            frozenset({("app.py", 2), ("util.ts", 2), ("svc.go", 3)}),
            ("bandit", "mypy", "eslint", "tsc", "go_vet"),
            allow_repo_tools=True,
            which_fn=lambda name: f"/usr/bin/{name}",
            runner_fn=fake_runner,
        )
        self.assertEqual(len(results), 5)
        self.assertTrue(all(r["status"] == "COMPLETED" for r in results))
        self.assertEqual({f["analyzer"] for f in findings}, {"bandit", "mypy", "eslint", "tsc", "go_vet"})
        self.assertTrue(all(f["in_diff"] for f in findings))

    def test_gitleaks_redacts_secret_and_maps_staging_path(self) -> None:
        fake_secret = "ghp_" + "A" * 36
        seen_cmds: list[list[str]] = []

        def fake_runner(cmd, cwd, _timeout, _max_bytes):
            seen_cmds.append(cmd)
            payload = [
                {
                    "RuleID": "github-pat",
                    "File": str(cwd / "app.py"),
                    "StartLine": 2,
                    "Secret": fake_secret,
                    "Match": f"token = {fake_secret}",
                }
            ]
            return 1, json.dumps(payload).encode("utf-8"), b"", False

        results, findings = analyzers.run_analyzers(
            self.repo,
            ("app.py",),
            frozenset({("app.py", 2)}),
            ("gitleaks",),
            which_fn=lambda _name: "/usr/bin/gitleaks",
            runner_fn=fake_runner,
        )
        self.assertIn("--redact", seen_cmds[0])
        self.assertEqual(results[0]["status"], "COMPLETED")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["path"], "app.py")
        self.assertEqual(findings[0]["severity"], "high")
        self.assertNotIn(fake_secret, json.dumps(findings))

    def test_malformed_deep_json_and_timeout_fail_safely(self) -> None:
        deep = "[" * 10_000 + "]" * 10_000
        res, findings = analyzers.run_analyzers(
            self.repo,
            ("app.py",),
            frozenset(),
            ("ruff",),
            which_fn=lambda _name: "/usr/bin/ruff",
            runner_fn=lambda *_a: (0, deep.encode("utf-8"), b"", False),
        )
        self.assertEqual(res[0]["status"], "COMPLETED")
        self.assertEqual(findings, ())

        res2, findings2 = analyzers.run_analyzers(
            self.repo,
            ("app.py",),
            frozenset(),
            ("ruff",),
            which_fn=lambda _name: "/usr/bin/ruff",
            runner_fn=lambda *_a: (0, b"", b"", True),
        )
        self.assertEqual(res2[0]["status"], "TIMED_OUT")
        self.assertEqual(findings2, ())

    def test_symlink_escape_is_skipped(self) -> None:
        outside = Path(self.tmp.name) / "outside.py"
        outside.write_text("x = 1\n", encoding="utf-8")
        link = self.repo / "escape.py"
        try:
            link.symlink_to(outside)
        except OSError:
            self.skipTest("symlinks unavailable on this platform")
        called = False

        def fake_runner(*_args):
            nonlocal called
            called = True
            return 0, b"[]", b"", False

        res, _ = analyzers.run_analyzers(
            self.repo,
            ("escape.py",),
            frozenset({("escape.py", 1)}),
            ("ruff",),
            which_fn=lambda _name: "/usr/bin/ruff",
            runner_fn=fake_runner,
        )
        self.assertFalse(called)
        self.assertEqual(res[0]["status"], "SKIPPED_NO_MATCHING_FILES")

    def test_default_runner_kills_on_timeout_and_bounds_output(self) -> None:
        rc, out, _err, timed_out = analyzers._default_runner(
            [sys.executable, "-c", "import time; time.sleep(5)"],
            self.repo,
            timeout=1,
            max_bytes=1024,
        )
        self.assertTrue(timed_out)
        self.assertNotEqual(rc, 0)

        rc2, out2, _err2, timed_out2 = analyzers._default_runner(
            [sys.executable, "-c", "print('A' * 5000)"],
            self.repo,
            timeout=5,
            max_bytes=128,
        )
        self.assertFalse(timed_out2)
        self.assertEqual(rc2, 0)
        self.assertEqual(len(out2), 128)

    def test_context_builder_and_ai_reviewer_include_analyzer_evidence(self) -> None:
        fake_findings = (
            {
                "analyzer": "ruff",
                "rule_id": "F821",
                "severity": "high",
                "path": "app.py",
                "line": 2,
                "summary": "Undefined name `undefined_var`",
                "evidence": "External analyzer 'ruff' reported F821 at app.py:2",
                "in_diff": True,
                "verification_status": "analyzer_evidence",
            },
        )
        fake_results = (
            {"analyzer": "ruff", "status": "COMPLETED", "exit_code": 1, "findings_count": 1, "in_diff_count": 1},
        )
        with patch("reviewer.context_builder.run_analyzers", return_value=(fake_results, fake_findings)) as mock_run:
            ctx = build_review_context(self.repo, scope="worktree", analyzers=("ruff",))
            mock_run.assert_called_once()
        self.assertEqual(ctx.metadata()["analyzer_findings_count"], 1)

        client = _FakeClient([
            json.dumps({
                "findings": [{
                    "path": "app.py",
                    "line": 2,
                    "severity": "high",
                    "category": "correctness",
                    "summary": "undefined_var raises NameError",
                    "rationale": "Variable is never defined in scope",
                }]
            }),
            json.dumps({
                "verdicts": [{
                    "index": 0,
                    "verdict": "keep",
                    "confidence": "high",
                    "reason": "Confirmed by ruff F821 and diff",
                }]
            }),
        ])
        report = run_ai_review(ctx, client, confirm_upload=True)
        self.assertEqual(report["verifier_status"], "COMPLETED")
        self.assertIn("EXTERNAL ANALYZER EVIDENCE", client.prompts[0])
        self.assertIn("ruff:F821", client.prompts[0])
        self.assertIn("ruff:F821", client.prompts[1])
        md = format_ai_review_markdown(report)
        self.assertIn("## External analyzers", md)
        self.assertIn("ruff:F821", md)

    def test_cli_analyze_subcommand_json_and_fail_on(self) -> None:
        fake_findings = (
            {
                "analyzer": "ruff",
                "rule_id": "F821",
                "severity": "high",
                "path": "app.py",
                "line": 2,
                "summary": "Undefined name",
                "evidence": "External analyzer 'ruff' reported F821 at app.py:2",
                "in_diff": True,
                "verification_status": "analyzer_evidence",
            },
        )
        fake_results = (
            {"analyzer": "ruff", "status": "COMPLETED", "exit_code": 1, "findings_count": 1, "in_diff_count": 1},
        )
        buf = io.StringIO()
        with (
            patch("reviewer.cli.run_analyzers", return_value=(fake_results, fake_findings)),
            redirect_stdout(buf),
        ):
            rc = cli.main([
                "analyze",
                "--repo", str(self.repo),
                "--scope", "worktree",
                "--analyzers", "ruff",
                "--format", "json",
                "--fail-on", "high",
            ])
        self.assertEqual(rc, 3)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["model_calls"], 0)
        self.assertEqual(data["findings"][0]["rule_id"], "F821")
        self.assertFalse(data["merge_authorized"])


if __name__ == "__main__":
    unittest.main()
