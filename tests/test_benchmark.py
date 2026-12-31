"""Offline tests for Phase 4 ReviewBench harness, clean-change controls, and blind scorer."""
from __future__ import annotations

import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from reviewer import cli
from reviewer.benchmark import (
    BenchmarkError,
    evaluate_benchmark,
    format_scorecard_markdown,
    init_result_skeletons,
    load_json_bounded,
    run_local_cases,
    run_static_controls,
    validate_result_record,
)

ROOT = Path(__file__).resolve().parents[1]
CASES_PATH = ROOT / "benchmarks" / "cases.json"
CONTROLS_PATH = ROOT / "benchmarks" / "controls.json"


def _git(repo: Path, *args: str) -> str:
    env = os.environ.copy()
    env.update(
        GIT_AUTHOR_NAME="Test",
        GIT_AUTHOR_EMAIL="test@example.invalid",
        GIT_COMMITTER_NAME="Test",
        GIT_COMMITTER_EMAIL="test@example.invalid",
    )
    return subprocess.check_output(["git", *args], cwd=repo, env=env, text=True).strip()


class BenchmarkHarnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.cases_doc = json.loads(CASES_PATH.read_text(encoding="utf-8"))
        cls.controls_doc = json.loads(CONTROLS_PATH.read_text(encoding="utf-8"))
        cls.cases_by_id = {c["id"]: c for c in cls.cases_doc["cases"]}

    def test_init_skeletons_start_as_not_run_and_validate(self) -> None:
        skeletons = init_result_skeletons(
            self.cases_doc,
            reviewer="coderabbit",
            configuration="cli-v1",
            controls_doc=self.controls_doc,
        )
        self.assertEqual(len(skeletons), len(self.cases_doc["cases"]) + len(self.controls_doc["controls"]))
        for rec in skeletons:
            self.assertEqual(rec["status"], "NOT_RUN")
            self.assertEqual(rec["findings"], [])
            validate_result_record(rec, cases_by_id=self.cases_by_id)

    def test_validate_result_record_enforces_pinned_shas_and_secret_scrubbing(self) -> None:
        base_rec = {
            "case_id": "V01",
            "reviewer": "codex",
            "base_sha": self.cases_by_id["V01"]["base_sha"],
            "head_sha": self.cases_by_id["V01"]["head_sha"],
            "status": "COMPLETED",
            "findings": [
                {
                    "path": "src/a.ts",
                    "line": 10,
                    "summary": "Path traversal check missing",
                    "severity": "high",
                    "verification_status": "static_evidence",
                }
            ],
        }
        validate_result_record(base_rec, cases_by_id=self.cases_by_id)

        drifted = dict(base_rec, head_sha="f" * 40)
        with self.assertRaisesRegex(BenchmarkError, "PINNED_SHA_MISMATCH"):
            validate_result_record(drifted, cases_by_id=self.cases_by_id)

        leaked = dict(
            base_rec,
            findings=[
                {
                    "summary": "Exposed key ghp_" + "A" * 36,
                    "verification_status": "static_evidence",
                }
            ],
        )
        with self.assertRaisesRegex(BenchmarkError, "SENSITIVE_CONTENT_IN_RESULT"):
            validate_result_record(leaked, cases_by_id=self.cases_by_id)

        for bad_cost in (float("nan"), float("inf"), float("-inf"), -0.01):
            with self.assertRaisesRegex(BenchmarkError, "INVALID_COST_USD"):
                validate_result_record(dict(base_rec, cost_usd=bad_cost), cases_by_id=self.cases_by_id)

    def test_deeply_nested_benchmark_json_fails_safely(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "deep.json"
            bad.write_text("[" * 10_000 + "0" + "]" * 10_000, encoding="utf-8")
            try:
                data = load_json_bounded(bad)
            except BenchmarkError as exc:
                self.assertEqual(str(exc), "INVALID_BENCHMARK_JSON")
            else:
                with self.assertRaises(BenchmarkError):
                    validate_result_record(data)

    def test_run_static_controls_produces_zero_false_alarms(self) -> None:
        records = run_static_controls(self.controls_doc)
        self.assertEqual(len(records), len(self.controls_doc["controls"]))
        for rec in records:
            self.assertEqual(rec["status"], "COMPLETED")
            self.assertEqual(rec["model_tokens"], 0)
            self.assertEqual(rec["cost_usd"], 0.0)
            self.assertEqual(rec["findings"], [], msg=f"Unexpected false alarm on {rec['case_id']}")

        scorecard = evaluate_benchmark(records)
        row = scorecard["reviewers"][0]
        self.assertEqual(row["clean_control_completed"], len(records))
        self.assertEqual(row["clean_control_false_alarms"], 0)
        self.assertEqual(row["clean_control_false_alarm_rate"], 0.0)
        self.assertIsNone(row["recall"])

    def test_run_local_cases_handles_missing_and_present_checkouts(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "V01"
            repo.mkdir()
            _git(repo, "init", "-b", "main")
            (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
            _git(repo, "add", ".")
            _git(repo, "commit", "-m", "base")
            base_sha = _git(repo, "rev-parse", "HEAD")
            (repo / "a.py").write_text("x = 1\nverify = False\n", encoding="utf-8")
            _git(repo, "add", ".")
            _git(repo, "commit", "-m", "head")
            head_sha = _git(repo, "rev-parse", "HEAD")

            mini_cases = {
                "schema_version": "1.0",
                "cases": [
                    {
                        "id": "V01",
                        "repo": "example/one",
                        "pr_number": 1,
                        "pr_url": "https://github.com/example/one/pull/1",
                        "language": "Python",
                        "changed_lines": 1,
                        "files_changed": 1,
                        "scenario": "Present checkout",
                        "base_sha": base_sha,
                        "head_sha": head_sha,
                    },
                    {
                        "id": "V02",
                        "repo": "example/two",
                        "pr_number": 2,
                        "pr_url": "https://github.com/example/two/pull/2",
                        "language": "Python",
                        "changed_lines": 1,
                        "files_changed": 1,
                        "scenario": "Missing checkout",
                        "base_sha": "a" * 40,
                        "head_sha": "b" * 40,
                    },
                ],
            }
            records = run_local_cases(mini_cases, root)
            self.assertEqual(records[0]["status"], "COMPLETED")
            self.assertEqual(len(records[0]["findings"]), 1)
            self.assertIn("PY002", records[0]["findings"][0]["summary"])
            self.assertEqual(records[1]["status"], "NOT_RUN")

    def test_evaluate_benchmark_scores_precision_recall_f1_and_failures(self) -> None:
        refs = {
            "cases": {
                "V01": {
                    "expected_issues": [
                        {
                            "id": "I1",
                            "severity": "high",
                            "path": "src/auth.py",
                            "line": 20,
                            "keywords": ["token", "verify"],
                        },
                        {
                            "id": "I2",
                            "severity": "medium",
                            "path": "src/auth.py",
                            "line": 42,
                            "keywords": ["timeout"],
                        },
                    ]
                },
                "V02": {
                    "expected_issues": [
                        {
                            "id": "I3",
                            "severity": "high",
                            "path": "src/db.py",
                            "line": 12,
                            "keywords": ["sql"],
                        }
                    ]
                },
            }
        }
        records = [
            {
                "case_id": "V01",
                "reviewer": "ai-review",
                "configuration": "paired",
                "base_sha": "a" * 40,
                "head_sha": "b" * 40,
                "status": "COMPLETED",
                "model_tokens": 1200,
                "cost_usd": 0.02,
                "findings": [
                    {
                        "path": "src/auth.py",
                        "line": 22,
                        "summary": "TLS verify disabled on token call",
                        "severity": "high",
                        "verification_status": "reproduced",
                    },
                    {
                        "path": "src/other.py",
                        "line": 5,
                        "summary": "Stylistic nit",
                        "severity": "low",
                        "verification_status": "unverified",
                    },
                ],
            },
            {
                "case_id": "V02",
                "reviewer": "ai-review",
                "configuration": "paired",
                "base_sha": "c" * 40,
                "head_sha": "d" * 40,
                "status": "ERROR",
                "findings": [],
            },
            {
                "case_id": "C01",
                "reviewer": "ai-review",
                "configuration": "paired",
                "base_sha": "e" * 40,
                "head_sha": "f" * 40,
                "status": "COMPLETED",
                "model_tokens": 300,
                "cost_usd": 0.005,
                "findings": [
                    {
                        "path": "runner.py",
                        "line": 8,
                        "summary": "False alarm on safe subprocess",
                        "severity": "medium",
                        "verification_status": "unverified",
                    }
                ],
            },
        ]
        scorecard = evaluate_benchmark(records, refs)
        row = scorecard["reviewers"][0]
        self.assertEqual(row["status_counts"]["ERROR"], 1)
        self.assertEqual(row["completed_defect_prs"], 1)
        # 1 TP on V01 (I1); 1 FP on V01 + 1 FP on C01 = 2 FP; 1 FN on V01 (I2); V02 ERROR excluded.
        self.assertEqual(row["true_positives"], 1)
        self.assertEqual(row["false_positives"], 2)
        self.assertEqual(row["false_negatives"], 1)
        self.assertEqual(row["high_severity_misses"], 0)
        self.assertAlmostEqual(row["precision"], 0.3333)
        self.assertAlmostEqual(row["recall"], 0.5)
        self.assertAlmostEqual(row["f1"], 0.4)
        self.assertEqual(row["clean_control_false_alarms"], 1)
        self.assertEqual(row["total_model_tokens"], 1500)
        self.assertAlmostEqual(row["total_cost_usd"], 0.025)

        md = format_scorecard_markdown(scorecard)
        self.assertIn("Benchmark Evaluation Scorecard", md)
        self.assertIn("0.333", md)
        self.assertIn("N/A", format_scorecard_markdown(evaluate_benchmark([records[1]], refs)))

    def test_cli_benchmark_init_controls_and_score(self) -> None:
        out_init = io.StringIO()
        with redirect_stdout(out_init):
            rc_init = cli.main([
                "benchmark-init",
                "--cases", str(CASES_PATH),
                "--controls", str(CONTROLS_PATH),
                "--include-controls",
                "--reviewer", "coderabbit",
            ])
        self.assertEqual(rc_init, 0)
        init_records = json.loads(out_init.getvalue())
        self.assertEqual(len(init_records), 15)

        out_ctrl = io.StringIO()
        with redirect_stdout(out_ctrl):
            rc_ctrl = cli.main([
                "benchmark-controls",
                "--controls", str(CONTROLS_PATH),
                "--fail-on-false-alarm",
            ])
        self.assertEqual(rc_ctrl, 0)
        ctrl_records = json.loads(out_ctrl.getvalue())
        self.assertEqual(len(ctrl_records), 5)

        with tempfile.TemporaryDirectory() as td:
            res_file = Path(td) / "results.json"
            res_file.write_text(out_ctrl.getvalue(), encoding="utf-8")
            out_score = io.StringIO()
            with redirect_stdout(out_score):
                rc_score = cli.main([
                    "benchmark-score",
                    "--results", str(res_file),
                    "--cases", str(CASES_PATH),
                    "--format", "json",
                ])
            self.assertEqual(rc_score, 0)
            score = json.loads(out_score.getvalue())
            self.assertEqual(score["reviewers"][0]["clean_control_false_alarms"], 0)

            bad_file = Path(td) / "bad.json"
            bad_file.write_text(json.dumps({"case_id": "V01"}), encoding="utf-8")
            err = io.StringIO()
            with redirect_stderr(err):
                rc_bad = cli.main(["benchmark-score", "--results", str(bad_file)])
            self.assertEqual(rc_bad, 2)
            self.assertIn("MISSING_FIELD", err.getvalue())


if __name__ == "__main__":
    unittest.main()
