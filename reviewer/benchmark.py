"""Offline ReviewBench and clean-change control harness and blind scorer.

Zero external network calls and zero execution of reviewed repository code.
All result records follow ``benchmarks/evaluation/result.schema.json``.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .analyzers import parse_analyzer_selection, run_analyzers
from .engine import review
from .experiment import _sensitive
from .gitdiff import GitReviewError, _resolve, snapshot
from .pr_checks import _safe_markdown

CASE_ID_RE = re.compile(r"^(?:V|C)[0-9]{2}$")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
ALLOWED_STATUSES = frozenset({"NOT_RUN", "BLOCKED", "COMPLETED", "ERROR", "SKIPPED"})
ALLOWED_VERIFICATION = frozenset({"unverified", "static_evidence", "reproduced"})
ALLOWED_SEVERITIES = frozenset({"critical", "high", "medium", "low", "informational", "unknown"})
MAX_BENCHMARK_JSON_BYTES = 512_000


class BenchmarkError(ValueError):
    """Sanitized benchmark input, validation, or execution error."""


def load_json_bounded(path: Path, *, max_bytes: int = MAX_BENCHMARK_JSON_BYTES) -> Any:
    """Read and parse JSON strictly within byte and recursion bounds."""
    try:
        if not path.is_file() or path.stat().st_size > max_bytes:
            raise BenchmarkError("INVALID_BENCHMARK_FILE")
        return json.loads(path.read_text(encoding="utf-8"))
    except BenchmarkError:
        raise
    except (OSError, UnicodeError, ValueError, RecursionError):
        raise BenchmarkError("INVALID_BENCHMARK_JSON") from None


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def validate_result_record(
    record: Any,
    *,
    cases_by_id: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Validate a single benchmark result record against ``result.schema.json``."""
    if not isinstance(record, dict):
        raise BenchmarkError("RESULT_MUST_BE_OBJECT")
    for req in ("case_id", "reviewer", "base_sha", "head_sha", "status", "findings"):
        if req not in record:
            raise BenchmarkError(f"MISSING_FIELD:{req}")

    case_id = record["case_id"]
    if not isinstance(case_id, str) or not CASE_ID_RE.fullmatch(case_id):
        raise BenchmarkError("INVALID_CASE_ID")

    reviewer = record["reviewer"]
    if not isinstance(reviewer, str) or not reviewer.strip() or len(reviewer) > 120:
        raise BenchmarkError("INVALID_REVIEWER")

    base_sha = record["base_sha"]
    head_sha = record["head_sha"]
    if not isinstance(base_sha, str) or not SHA_RE.fullmatch(base_sha):
        raise BenchmarkError("INVALID_BASE_SHA")
    if not isinstance(head_sha, str) or not SHA_RE.fullmatch(head_sha):
        raise BenchmarkError("INVALID_HEAD_SHA")

    if cases_by_id and case_id in cases_by_id:
        pinned = cases_by_id[case_id]
        if base_sha != pinned.get("base_sha") or head_sha != pinned.get("head_sha"):
            raise BenchmarkError(f"PINNED_SHA_MISMATCH:{case_id}")

    status = record["status"]
    if not isinstance(status, str) or status not in ALLOWED_STATUSES:
        raise BenchmarkError("INVALID_STATUS")

    notes = record.get("notes")
    if notes is not None:
        if not isinstance(notes, str) or _sensitive(notes):
            raise BenchmarkError("SENSITIVE_OR_INVALID_NOTES")

    model_tokens = record.get("model_tokens")
    if model_tokens is not None and (type(model_tokens) is not int or model_tokens < 0):
        raise BenchmarkError("INVALID_MODEL_TOKENS")

    cost_usd = record.get("cost_usd")
    if cost_usd is not None and (
        isinstance(cost_usd, bool)
        or not isinstance(cost_usd, (int, float))
        or not math.isfinite(cost_usd)
        or cost_usd < 0
    ):
        raise BenchmarkError("INVALID_COST_USD")

    findings = record["findings"]
    if not isinstance(findings, list):
        raise BenchmarkError("INVALID_FINDINGS_LIST")

    for item in findings:
        if not isinstance(item, dict):
            raise BenchmarkError("INVALID_FINDING_OBJECT")
        summary = item.get("summary")
        if not isinstance(summary, str) or not summary.strip():
            raise BenchmarkError("INVALID_FINDING_SUMMARY")
        if _sensitive(summary):
            raise BenchmarkError("SENSITIVE_CONTENT_IN_RESULT")
        v_status = item.get("verification_status")
        if not isinstance(v_status, str) or v_status not in ALLOWED_VERIFICATION:
            raise BenchmarkError("INVALID_VERIFICATION_STATUS")
        path = item.get("path")
        if path is not None and not isinstance(path, str):
            raise BenchmarkError("INVALID_FINDING_PATH")
        line = item.get("line")
        if line is not None and (type(line) is not int or line < 1):
            raise BenchmarkError("INVALID_FINDING_LINE")
        sev = item.get("severity")
        if sev is not None and (not isinstance(sev, str) or sev not in ALLOWED_SEVERITIES):
            raise BenchmarkError("INVALID_FINDING_SEVERITY")
        conf = item.get("confidence")
        if conf is not None and (
            isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0 <= float(conf) <= 1
        ):
            raise BenchmarkError("INVALID_FINDING_CONFIDENCE")
        evidence = item.get("evidence")
        if evidence is not None:
            if not isinstance(evidence, str) or _sensitive(evidence):
                raise BenchmarkError("SENSITIVE_CONTENT_IN_RESULT")

    return record


def load_result_records(
    paths: list[Path],
    *,
    cases_by_id: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Load and validate result records from JSON files or directories."""
    files: list[Path] = []
    for p in paths:
        if p.is_dir():
            files.extend(sorted(item for item in p.iterdir() if item.is_file() and item.suffix == ".json"))
        elif p.is_file():
            files.append(p)
        else:
            raise BenchmarkError("RESULT_PATH_NOT_FOUND")
    if not files:
        raise BenchmarkError("NO_RESULT_FILES")

    records: list[dict[str, Any]] = []
    for file_path in files:
        data = load_json_bounded(file_path)
        items = data if isinstance(data, list) else [data]
        for entry in items:
            records.append(validate_result_record(entry, cases_by_id=cases_by_id))
    return records


def init_result_skeletons(
    cases_doc: dict[str, Any],
    *,
    reviewer: str,
    configuration: str = "default",
    version: str = "",
    controls_doc: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Create ``NOT_RUN`` result templates for pinned ReviewBench cases (and optional controls)."""
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise BenchmarkError("INVALID_REVIEWER")
    cases = cases_doc.get("cases")
    if not isinstance(cases, list) or not cases:
        raise BenchmarkError("INVALID_CASES_DOC")

    skeletons: list[dict[str, Any]] = []
    for case in cases:
        skeletons.append({
            "case_id": case["id"],
            "reviewer": reviewer.strip(),
            "configuration": configuration,
            "version": version,
            "base_sha": case["base_sha"],
            "head_sha": case["head_sha"],
            "status": "NOT_RUN",
            "model_tokens": None,
            "cost_usd": None,
            "notes": "Initialized as NOT_RUN; no live review executed.",
            "findings": [],
        })
    if controls_doc is not None:
        for ctrl in controls_doc.get("controls", []):
            zero_sha = "0" * 40
            skeletons.append({
                "case_id": ctrl["id"],
                "reviewer": reviewer.strip(),
                "configuration": configuration,
                "version": version,
                "base_sha": zero_sha,
                "head_sha": zero_sha,
                "status": "NOT_RUN",
                "model_tokens": None,
                "cost_usd": None,
                "notes": "Synthetic clean control initialized as NOT_RUN.",
                "findings": [],
            })
    return skeletons


def _git_fixture(repo: Path, *args: str) -> None:
    env = os.environ.copy()
    env.update(
        GIT_AUTHOR_NAME="Benchmark Fixture",
        GIT_AUTHOR_EMAIL="fixture@example.invalid",
        GIT_COMMITTER_NAME="Benchmark Fixture",
        GIT_COMMITTER_EMAIL="fixture@example.invalid",
    )
    subprocess.run(
        ["git", *args],
        cwd=repo,
        env=env,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _static_report_to_findings(
    report: dict[str, Any],
    analyzer_findings: tuple[dict[str, Any], ...] = (),
) -> list[dict[str, Any]]:
    converted: list[dict[str, Any]] = []
    for item in report.get("findings", []):
        entry: dict[str, Any] = {
            "summary": f"{item['rule_id']}: {item['summary']}",
            "severity": item.get("severity", "medium"),
            "verification_status": "static_evidence",
            "evidence": item.get("evidence", ""),
        }
        if item.get("path"):
            entry["path"] = item["path"]
        if isinstance(item.get("line"), int) and item["line"] >= 1:
            entry["line"] = item["line"]
        converted.append(entry)
    for af in analyzer_findings:
        if not af.get("in_diff"):
            continue
        entry = {
            "summary": f"{af['analyzer']}:{af['rule_id']}: {af['summary']}",
            "severity": af.get("severity", "medium"),
            "verification_status": "static_evidence",
            "evidence": af.get("evidence", ""),
        }
        if af.get("path"):
            entry["path"] = af["path"]
        if isinstance(af.get("line"), int) and af["line"] >= 1:
            entry["line"] = af["line"]
        converted.append(entry)
    return converted


def run_static_controls(
    controls_doc: dict[str, Any],
    *,
    reviewer: str = "ai-code-reviewer-static",
    analyzers: str = "none",
    allow_repo_tools: bool = False,
) -> list[dict[str, Any]]:
    """Materialize synthetic clean controls in disposable Git repos and run static checks."""
    controls = controls_doc.get("controls")
    if not isinstance(controls, list) or not controls:
        raise BenchmarkError("INVALID_CONTROLS_DOC")
    selected = parse_analyzer_selection(analyzers)
    records: list[dict[str, Any]] = []

    for ctrl in controls:
        with tempfile.TemporaryDirectory(prefix=f"aicr-ctrl-{ctrl['id']}-") as td:
            repo = Path(td)
            _git_fixture(repo, "init", "-b", "main")
            files = ctrl["files"]
            for rel_path, spec in files.items():
                target = (repo / rel_path).resolve()
                if not target.is_relative_to(repo.resolve()):
                    raise BenchmarkError("CONTROL_PATH_ESCAPE")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(spec["base"], encoding="utf-8")
            _git_fixture(repo, "add", ".")
            _git_fixture(repo, "commit", "-m", f"base {ctrl['id']}")
            base_sha = _resolve(repo, "HEAD")

            for rel_path, spec in files.items():
                target = repo / rel_path
                target.write_text(spec["head"], encoding="utf-8")
            _git_fixture(repo, "add", ".")
            _git_fixture(repo, "commit", "-m", f"head {ctrl['id']}")
            head_sha = _resolve(repo, "HEAD")

            report = review(repo, base_sha, head_sha)
            analyzer_findings: tuple[dict[str, Any], ...] = ()
            if selected:
                snap = snapshot(repo, base_sha, head_sha)
                added = frozenset((x.path, x.number) for x in snap.added_lines)
                _, analyzer_findings = run_analyzers(
                    repo,
                    snap.changed_paths,
                    added,
                    selected,
                    allow_repo_tools=allow_repo_tools,
                )
            findings = _static_report_to_findings(report, analyzer_findings)
            records.append(validate_result_record({
                "case_id": ctrl["id"],
                "reviewer": reviewer,
                "configuration": f"static+analyzers={analyzers}",
                "version": str(report.get("reviewer_version") or ""),
                "base_sha": base_sha,
                "head_sha": head_sha,
                "status": "COMPLETED",
                "timestamp_utc": _utc_now_iso(),
                "model_tokens": 0,
                "cost_usd": 0.0,
                "notes": f"Clean control {ctrl['id']} ({ctrl['language']}): offline static check only.",
                "findings": findings,
            }))
    return records


def run_local_cases(
    cases_doc: dict[str, Any],
    repos_root: Path,
    *,
    reviewer: str = "ai-code-reviewer-static",
    analyzers: str = "none",
    allow_repo_tools: bool = False,
) -> list[dict[str, Any]]:
    """Run offline static checks on already-cloned local ReviewBench snapshots (never fetches)."""
    cases = cases_doc.get("cases")
    if not isinstance(cases, list) or not cases:
        raise BenchmarkError("INVALID_CASES_DOC")
    selected = parse_analyzer_selection(analyzers)
    root = repos_root.expanduser().resolve()
    records: list[dict[str, Any]] = []

    for case in cases:
        cid = case["id"]
        repo_slug = case["repo"].replace("/", "__")
        candidate = next(
            (p for p in (root / cid, root / repo_slug, root / case["repo"].split("/")[-1]) if (p / ".git").exists()),
            None,
        )
        if candidate is None:
            records.append({
                "case_id": cid,
                "reviewer": reviewer,
                "configuration": f"static+analyzers={analyzers}",
                "base_sha": case["base_sha"],
                "head_sha": case["head_sha"],
                "status": "NOT_RUN",
                "model_tokens": None,
                "cost_usd": None,
                "notes": "Local pinned snapshot checkout not present; network fetch disabled.",
                "findings": [],
            })
            continue
        try:
            base_sha = _resolve(candidate, case["base_sha"])
            head_sha = _resolve(candidate, case["head_sha"])
            if base_sha != case["base_sha"] or head_sha != case["head_sha"]:
                raise GitReviewError("PINNED_SHA_NOT_PRESENT")
            report = review(candidate, base_sha, head_sha)
            analyzer_findings: tuple[dict[str, Any], ...] = ()
            if selected:
                snap = snapshot(candidate, base_sha, head_sha)
                added = frozenset((x.path, x.number) for x in snap.added_lines)
                _, analyzer_findings = run_analyzers(
                    candidate,
                    snap.changed_paths,
                    added,
                    selected,
                    allow_repo_tools=allow_repo_tools,
                )
            records.append(validate_result_record({
                "case_id": cid,
                "reviewer": reviewer,
                "configuration": f"static+analyzers={analyzers}",
                "version": str(report.get("reviewer_version") or ""),
                "base_sha": base_sha,
                "head_sha": head_sha,
                "status": "COMPLETED",
                "timestamp_utc": _utc_now_iso(),
                "model_tokens": 0,
                "cost_usd": 0.0,
                "notes": f"Offline static run on local checkout of {case['repo']}.",
                "findings": _static_report_to_findings(report, analyzer_findings),
            }))
        except GitReviewError as exc:
            records.append({
                "case_id": cid,
                "reviewer": reviewer,
                "configuration": f"static+analyzers={analyzers}",
                "base_sha": case["base_sha"],
                "head_sha": case["head_sha"],
                "status": "ERROR",
                "model_tokens": None,
                "cost_usd": None,
                "notes": f"Snapshot error: {exc}",
                "findings": [],
            })
    return records


def _finding_matches_issue(finding: dict[str, Any], issue: dict[str, Any], line_tolerance: int) -> bool:
    exp_path = issue.get("path")
    if exp_path:
        f_path = finding.get("path")
        if not f_path or f_path.lstrip("./") != exp_path.lstrip("./"):
            return False
    exp_line = issue.get("line")
    if isinstance(exp_line, int):
        f_line = finding.get("line")
        if not isinstance(f_line, int) or abs(f_line - exp_line) > line_tolerance:
            return False
    keywords = issue.get("keywords") or []
    if keywords:
        haystack = f"{finding.get('summary', '')} {finding.get('evidence', '')}".lower()
        if not any(str(kw).lower() in haystack for kw in keywords if str(kw).strip()):
            return False
    return True


def evaluate_benchmark(
    records: list[dict[str, Any]],
    references: dict[str, Any] | None = None,
    *,
    line_tolerance: int = 5,
) -> dict[str, Any]:
    """Score validated result records against reference defect labels and clean controls."""
    if type(line_tolerance) is not int or line_tolerance < 0:
        raise BenchmarkError("INVALID_LINE_TOLERANCE")

    ref_cases = (references or {}).get("cases", {}) if isinstance(references, dict) else {}
    if not isinstance(ref_cases, dict):
        raise BenchmarkError("INVALID_REFERENCES_FORMAT")

    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for rec in records:
        validate_result_record(rec)
        key = (rec["reviewer"], str(rec.get("configuration") or "default"))
        grouped[key].append(rec)

    summaries: list[dict[str, Any]] = []
    for (reviewer, config), group in sorted(grouped.items()):
        status_counts: dict[str, int] = {st: 0 for st in ALLOWED_STATUSES}
        verif_counts: dict[str, int] = {vk: 0 for vk in ALLOWED_VERIFICATION}
        tp = 0
        fp = 0
        fn = 0
        high_misses = 0
        completed_defect_prs = 0
        clean_total = 0
        clean_completed = 0
        clean_false_alarms = 0
        tokens_sum = 0
        has_tokens = False
        cost_sum = 0.0
        has_cost = False

        for rec in group:
            st = rec["status"]
            status_counts[st] += 1
            if rec.get("model_tokens") is not None:
                tokens_sum += int(rec["model_tokens"])
                has_tokens = True
            if rec.get("cost_usd") is not None:
                cost_sum += float(rec["cost_usd"])
                has_cost = True

            cid = rec["case_id"]
            is_control = cid.startswith("C")
            if is_control:
                clean_total += 1

            if st != "COMPLETED":
                # ERROR, BLOCKED, NOT_RUN, SKIPPED never count as zero-finding success.
                continue

            findings = rec["findings"]
            for f in findings:
                verif_counts[f["verification_status"]] += 1

            if is_control:
                clean_completed += 1
                clean_false_alarms += len(findings)
                fp += len(findings)
                continue

            completed_defect_prs += 1
            case_ref = ref_cases.get(cid)
            if not isinstance(case_ref, dict):
                continue

            expected_issues = case_ref.get("expected_issues", [])
            if not isinstance(expected_issues, list):
                raise BenchmarkError(f"INVALID_REFERENCE_ISSUES:{cid}")

            adjudicated = case_ref.get("adjudicated")
            if isinstance(adjudicated, dict):
                matched_ids: set[str] = set()
                for idx, _f in enumerate(findings):
                    adj = adjudicated.get(str(idx))
                    if isinstance(adj, dict) and adj.get("label") == "tp":
                        tp += 1
                        if isinstance(adj.get("issue_id"), str):
                            matched_ids.add(adj["issue_id"])
                    else:
                        fp += 1
                for issue in expected_issues:
                    iid = str(issue.get("id") or "")
                    if iid not in matched_ids:
                        fn += 1
                        if str(issue.get("severity") or "").lower() in ("critical", "high"):
                            high_misses += 1
                continue

            matched_indices: set[int] = set()
            for f in findings:
                hit = next(
                    (
                        idx
                        for idx, issue in enumerate(expected_issues)
                        if idx not in matched_indices and _finding_matches_issue(f, issue, line_tolerance)
                    ),
                    None,
                )
                if hit is not None:
                    matched_indices.add(hit)
                    tp += 1
                else:
                    fp += 1

            for idx, issue in enumerate(expected_issues):
                if idx not in matched_indices:
                    fn += 1
                    if str(issue.get("severity") or "").lower() in ("critical", "high"):
                        high_misses += 1

        precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else None
        recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else None
        f1 = (
            round(2 * precision * recall / (precision + recall), 4)
            if precision is not None and recall is not None and (precision + recall) > 0
            else None
        )
        fp_per_pr = round(fp / completed_defect_prs, 4) if completed_defect_prs > 0 else None
        clean_rate = round(clean_false_alarms / clean_completed, 4) if clean_completed > 0 else None

        summaries.append({
            "reviewer": reviewer,
            "configuration": config,
            "total_records": len(group),
            "status_counts": status_counts,
            "completed_defect_prs": completed_defect_prs,
            "true_positives": tp,
            "false_positives": fp,
            "false_negatives": fn,
            "high_severity_misses": high_misses,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "false_positives_per_completed_pr": fp_per_pr,
            "clean_control_count": clean_total,
            "clean_control_completed": clean_completed,
            "clean_control_false_alarms": clean_false_alarms,
            "clean_control_false_alarm_rate": clean_rate,
            "verification_breakdown": verif_counts,
            "total_model_tokens": tokens_sum if has_tokens else None,
            "total_cost_usd": round(cost_sum, 6) if has_cost else None,
        })

    return {
        "schema_version": "benchmark-scorecard-v1",
        "total_records": len(records),
        "reviewers": summaries,
        "caveats": [
            "NOT_RUN, BLOCKED, ERROR, and SKIPPED records are excluded from precision/recall denominators and never treated as zero-finding passes.",
            "Undefined precision, recall, or F1 (zero denominator) is reported as null/N/A.",
            "Adjudicated human review is required before treating heuristic path/line/keyword matches as ground truth.",
        ],
    }


def _fmt_metric(val: float | None) -> str:
    return "N/A" if val is None else f"{val:.3f}"


def format_scorecard_markdown(scorecard: dict[str, Any]) -> str:
    """Render a sanitized Markdown benchmark scorecard."""
    lines = [
        "# Benchmark Evaluation Scorecard",
        "",
        f"Total validated records: {scorecard['total_records']}",
        "",
        "| Reviewer | Config | Completed (Defect / Clean) | TP | FP | FN | High Misses | Precision | Recall | F1 | Clean False Alarms | Tokens | Cost USD |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in scorecard["reviewers"]:
        tok = "N/A" if row["total_model_tokens"] is None else str(row["total_model_tokens"])
        cost = "N/A" if row["total_cost_usd"] is None else f"${row['total_cost_usd']:.4f}"
        lines.append(
            f"| {_safe_markdown(row['reviewer'])} | {_safe_markdown(row['configuration'])} | "
            f"{row['completed_defect_prs']} / {row['clean_control_completed']} | "
            f"{row['true_positives']} | {row['false_positives']} | {row['false_negatives']} | "
            f"{row['high_severity_misses']} | {_fmt_metric(row['precision'])} | "
            f"{_fmt_metric(row['recall'])} | {_fmt_metric(row['f1'])} | "
            f"{row['clean_control_false_alarms']} | {tok} | {cost} |"
        )
    lines.extend(["", "## Methodology Caveats", *[f"- {c}" for c in scorecard["caveats"]]])
    return "\n".join(lines)
