"""Diff-review pipeline and portable JSON report."""
from __future__ import annotations
from pathlib import Path
from typing import Any
from . import __version__
from .gitdiff import snapshot
from .model import Finding
from .policy import TaskPolicy, check_task_scope
from .rules import check_added_lines

SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2}

def review(repo: Path, base: str, head: str, policy: TaskPolicy | None = None,
           max_bytes: int = 500_000) -> dict[str, Any]:
    diff = snapshot(repo, base, head, max_bytes=max_bytes)
    findings: list[Finding] = check_added_lines(diff)
    if policy:
        findings.extend(check_task_scope(diff.changed_paths, policy))
    findings = list({(f.rule_id, f.path, f.line, f.evidence): f for f in findings}.values())
    findings.sort(key=lambda f: (SEVERITY_RANK.get(f.severity, 3),
                                 f.path or "", f.line or 0, f.rule_id))
    return {
        "schema_version": "0.1",
        "reviewer_version": __version__,
        "mode": "local_static_only",
        "status": "COMPLETED",
        "base_sha": diff.base_sha,
        "head_sha": diff.head_sha,
        "diff_sha256": diff.diff_sha256,
        "diff_bytes": diff.diff_bytes,
        "changed_paths": list(diff.changed_paths),
        "findings": [f.as_dict() for f in findings],
        "acceptance_criteria": list(policy.acceptance_criteria) if policy else [],
        "acceptance_criteria_verified": False,
        "caveats": [
            "Heuristic findings are not verified exploits or confirmed defects.",
            "No AI model, tests, commands from the repository, or untrusted code were executed.",
            "No findings does not imply safe code or fulfilled task requirements.",
            "Only added text lines are checked by static rules; binary changes are not analyzed.",
            "Credential checks recognize selected high-confidence token formats and are not exhaustive.",
        ],
    }
