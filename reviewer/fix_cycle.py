"""Read-only repair planning and conservative static rechecks for coding agents.

No patch is applied, no agent/test is executed, and no Orbit ledger is written.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path
from typing import Any
from .gitdiff import GitReviewError, _git, _resolve
from .rules import PRIVATE_KEY, AWS_ID, MORE_SECRETS, SHELL_TRUE, VERIFY_FALSE

SHA = re.compile(r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$")
ALLOWED_RULES = {"SEC001", "PY001", "PY002", "POL001", "POL002"}
MAX_FINDINGS = 40
BEHAVIOR_OUTCOMES = {"SYMPTOM_OBSERVED", "SYMPTOM_ABSENT", "BLOCKED", "NOT_RUN"}
FIX_HINTS = {
    "SEC001": "Investigate potential credential disclosure; remove hard-coded secrets, revoke/rotate real exposed credentials, and add a regression check. Never echo secret values.",
    "PY001": "Check whether shell=True allows untrusted input; prefer argument-vector execution where possible. Add focused regression tests.",
    "PY002": "Restore TLS certificate verification or document a genuinely safe test-only exception. Add a targeted test.",
    "POL001": "Verify this change against owner-approved file scope; obtain approval before expanding the scope.",
    "POL002": "Investigate whether required implementation paths are missing and verify acceptance criteria with the owner.",
}
MATCH_RULE = {
    "SEC001": (PRIVATE_KEY, AWS_ID, MORE_SECRETS),
    "PY001": (SHELL_TRUE,),
    "PY002": (VERIFY_FALSE,),
}


class FixCycleError(Exception):
    """A sanitized, actionable blocker."""


def _path(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value or len(value) > 1024:
        raise FixCycleError("INVALID_FINDING_PATH")
    if (value.startswith("/") or "\\" in value or "\x00" in value
        or any(chunk in ("..", "") for chunk in value.split("/"))
        or any(ord(c) < 32 for c in value)):
        raise FixCycleError("UNSAFE_FINDING_PATH")
    return value


def _validated(report: Any) -> tuple[str, str, list[dict[str, Any]]]:
    if not isinstance(report, dict):
        raise FixCycleError("INVALID_REVIEW_REPORT")
    base, head = report.get("base_sha"), report.get("head_sha")
    if not all(isinstance(s, str) and SHA.fullmatch(s) for s in (base, head)):
        raise FixCycleError("INVALID_REPORT_SHAS")
    findings = report.get("findings")
    if not isinstance(findings, list) or len(findings) > MAX_FINDINGS:
        raise FixCycleError("INVALID_FINDINGS")
    prepared = []
    for item in findings:
        if not isinstance(item, dict) or item.get("rule_id") not in ALLOWED_RULES:
            raise FixCycleError("UNSUPPORTED_REVIEW_FINDING")
        line, severity = item.get("line"), item.get("severity")
        if line is not None and (type(line) is not int or line < 1):
            raise FixCycleError("INVALID_FINDING_LINE")
        if severity not in ("high", "medium", "low"):
            raise FixCycleError("INVALID_FINDING_SEVERITY")
        prepared.append({"rule_id": item["rule_id"], "path": _path(item.get("path")),
                         "line": line, "severity": severity})
    return base, head, prepared


def _key(item: dict[str, Any], original_head: str) -> str:
    body = f"{original_head}:{item['rule_id']}:{item['path']}:{item['line']}"
    return hashlib.sha256(body.encode()).hexdigest()[:16]


def plan_repairs(report: Any, *, attempt: int = 0, max_attempts: int = 2) -> dict[str, Any]:
    if type(attempt) is not int or type(max_attempts) is not int or not 0 <= attempt <= max_attempts <= 3:
        raise FixCycleError("INVALID_RETRY_BUDGET")
    base, head, findings = _validated(report)
    rank = {"high": 0, "medium": 1, "low": 2}
    tasks = [{
        "issue_id": _key(item, head),
        "rule_id": item["rule_id"],
        "severity": item["severity"],
        "path": item["path"],
        "line": item["line"],
        "fix_guidance": FIX_HINTS[item["rule_id"]],
        "scope": "HUMAN_APPROVED_PATH_ONLY" if item["path"] else "OWNER_SCOPE_DECISION_REQUIRED",
        "verification_required": ["review patch", "run relevant authorized tests", "independent recheck"],
    } for item in findings]
    tasks.sort(key=lambda task: (rank[task["severity"]], task["path"] or "", task["issue_id"]))
    state = ("NO_CONFIGURED_STATIC_FINDINGS_UNVERIFIED" if not tasks else
             "ESCALATE_TO_HUMAN" if attempt >= max_attempts else "READY_FOR_AUTHORIZED_AGENT")
    return {
        "schema_version": "fix-plan-v1",
        "state": state,
        "source_base_sha": base,
        "source_head_sha": head,
        "attempt": attempt,
        "max_attempts": max_attempts,
        "tasks": tasks,
        "agent_executed": False,
        "fix_applied": False,
        "fix_verified": False,
        "writes_authorized": False,
        "merge_authorized": False,
        "note": "A host coding agent may apply separately authorized edits only; this plan grants no write permissions.",
    }


def _is_descendant(repo: Path, original: str, candidate: str) -> bool:
    try:
        result = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", original, candidate],
                                capture_output=True, timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise FixCycleError("GIT_ANCESTRY_UNAVAILABLE") from None
    return result.returncode == 0


def _behavior_checks(records: list[Any], issue_ids: set[str], original: str,
                     candidate: str) -> dict[str, dict[str, str]]:
    if not isinstance(records, list) or len(records) > MAX_FINDINGS:
        raise FixCycleError("INVALID_BEHAVIOR_EVIDENCE")
    checks = {}
    for record in records:
        if not isinstance(record, dict) or set(record) != {"issue_id", "check_sha256", "baseline", "candidate"}:
            raise FixCycleError("INVALID_BEHAVIOR_RECORD")
        issue_id, check = record["issue_id"], record["check_sha256"]
        if not isinstance(issue_id, str) or issue_id not in issue_ids or issue_id in checks:
            raise FixCycleError("INVALID_BEHAVIOR_ISSUE")
        if not isinstance(check, str) or not re.fullmatch(r"[0-9a-f]{64}", check):
            raise FixCycleError("INVALID_BEHAVIOR_CHECK_DIGEST")
        for field, expected in (("baseline", original), ("candidate", candidate)):
            run = record[field]
            if not isinstance(run, dict) or set(run) != {"head_sha", "outcome"}:
                raise FixCycleError("INVALID_BEHAVIOR_RUN")
            if run["head_sha"] != expected:
                raise FixCycleError("BEHAVIOR_HEAD_MISMATCH")
            if not isinstance(run["outcome"], str) or run["outcome"] not in BEHAVIOR_OUTCOMES:
                raise FixCycleError("INVALID_BEHAVIOR_OUTCOME")
        changed = (original != candidate and record["baseline"]["outcome"] == "SYMPTOM_OBSERVED"
                   and record["candidate"]["outcome"] == "SYMPTOM_ABSENT")
        checks[issue_id] = {
            "behavior_status": "CALLER_REPORTED_CHANGE" if changed else "INCONCLUSIVE",
            "check_sha256": check,
            "baseline_outcome": record["baseline"]["outcome"],
            "candidate_outcome": record["candidate"]["outcome"],
        }
    return checks


def recheck_fixes(repo: Path, old_report: Any, new_head: str, *, max_bytes: int = 64_000,
                  behavior_evidence: list[Any] | None = None) -> dict[str, Any]:
    """Search complete files for original rule patterns in descendant commit.

    Not detected != fixed; user/host must perform real tests, inspect patch and approve.
    """
    _, old_head, findings = _validated(old_report)
    if type(max_bytes) is not int or not 256 <= max_bytes <= 200_000:
        raise FixCycleError("INVALID_FILE_BUDGET")
    repo = repo.expanduser().resolve()
    try:
        original = _resolve(repo, old_head)
        candidate = _resolve(repo, new_head)
    except GitReviewError:
        raise FixCycleError("INVALID_GIT_COMMIT") from None
    if not _is_descendant(repo, original, candidate):
        raise FixCycleError("NEW_HEAD_NOT_DESCENDANT")
    behavior = _behavior_checks(
        [] if behavior_evidence is None else behavior_evidence,
        {_key(item, old_head) for item in findings}, original, candidate,
    )
    checks = []
    for item in findings:
        state = "NEEDS_HUMAN_VERIFICATION"
        rule, path = item["rule_id"], item["path"]
        if rule in MATCH_RULE and path is not None:
            try:
                content = _git(repo, "show", f"{candidate}:{path}", max_bytes=max_bytes).decode("utf-8", "replace")
            except GitReviewError:
                state = "NEEDS_HUMAN_VERIFICATION"
            else:
                if any(p.search(content) for p in MATCH_RULE[rule]):
                    state = "STILL_DETECTED"
                else:
                    state = "NOT_DETECTED_NEEDS_TESTS"
        issue_id = _key(item, old_head)
        checks.append({"issue_id": issue_id, "rule_id": rule, "path": path, "status": state,
                       **behavior.get(issue_id, {"behavior_status": "NOT_PROVIDED"})})
    still = sum(c["status"] == "STILL_DETECTED" for c in checks)
    return {
        "schema_version": "fix-recheck-v1",
        "source_head_sha": original,
        "candidate_head_sha": candidate,
        "state": "NEEDS_FIX" if still else "NEEDS_VERIFICATION",
        "checks": checks,
        "still_detected": still,
        "fix_verified": False,
        "tests_run": False,
        "merge_authorized": False,
        "note": "Absence of these narrow patterns does not prove defects fixed or task criteria met.",
    }
