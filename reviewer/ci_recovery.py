"""Read-only CI failure classification. Never executes commands or writes fixes."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

MAX_INPUT_BYTES = 131_072

# Order is intentional: infrastructure evidence beats a generic 'tests failed' string.
RULES = (
    ("RUNNER_OR_BILLING", re.compile(r"no hosted runners|runner.*(offline|unavailable|not found)|billing.*(problem|failed|disabled|limit)|spending limit", re.I),
     "Check Actions settings, runner availability, plan limits and billing; do not edit application code."),
    ("PERMISSIONS", re.compile(r"permission denied|resource not accessible by integration|403 forbidden|insufficient permissions", re.I),
     "Inspect the permission failure and request an authorized owner change."),
    ("DEPENDENCY", re.compile(r"no matching distribution|module not found|modulenotfounderror|npm err!|could not resolve dependency|lockfile.*out of date", re.I),
     "Inspect lockfiles, dependencies and the runner environment in a disposable checkout."),
    ("WORKFLOW_CONFIG", re.compile(r"invalid workflow file|the workflow is not valid|yaml parse error|unexpected value .*workflow", re.I),
     "Review workflow syntax and the provider schema before proposing an edit."),
    ("BUILD", re.compile(r"compilation failed|build failed|syntaxerror|typeerror:.*not assignable", re.I),
     "Reproduce the build failure in an approved environment before preparing a scoped fix."),
    ("TEST", re.compile(r"assertionerror|tests? failed|failed tests?|test suite failed|\bFAIL:\s|\bFAILED\s+\(", re.I),
     "Reproduce the reported test failure in the exact environment before preparing a repair."),
    ("TIMEOUT", re.compile(r"timed out|timeout exceeded|exceeded.*execution time", re.I),
     "Inspect timings, resource limits and external dependencies before adjusting limits."),
)


def diagnose_ci(record: Any, *, digest: str | None = None) -> dict[str, Any]:
    """Only grounded metadata and canned actions are returned; raw logs never leave."""
    if not isinstance(record, dict):
        raise ValueError("CI_RECORD_NOT_OBJECT")
    if set(record) - {"conclusion", "status", "steps", "log_excerpt", "provider", "run_id"}:
        raise ValueError("UNKNOWN_CI_FIELDS")
    conclusion = record.get("conclusion")
    if conclusion not in ("success", "failure", "cancelled", "timed_out", "skipped", None):
        raise ValueError("INVALID_CONCLUSION")
    status = record.get("status", "completed")
    if status not in ("queued", "in_progress", "completed"):
        raise ValueError("INVALID_STATUS")
    steps = record.get("steps")
    if steps is not None and (not isinstance(steps, list) or len(steps) > 100):
        raise ValueError("INVALID_STEPS")
    for step in steps or []:
        if not isinstance(step, dict) or set(step) - {"name", "conclusion", "status", "log_excerpt"}:
            raise ValueError("INVALID_STEP")
        if step.get("conclusion") not in (None, "failure", "success", "skipped", "cancelled", "timed_out"):
            raise ValueError("INVALID_STEP_CONCLUSION")
        if not isinstance(step.get("name", ""), str):
            raise ValueError("INVALID_STEP_NAME")
        if not isinstance(step.get("log_excerpt", ""), str):
            raise ValueError("INVALID_STEP_LOG")
    logs = record.get("log_excerpt", "")
    if not isinstance(logs, str) or len(logs) > 100_000:
        raise ValueError("INVALID_LOG")
    aggregate = "\n".join([logs, *(step.get("log_excerpt", "") for step in steps or [])])
    if len(aggregate) > 120_000:
        raise ValueError("LOG_BUDGET_EXCEEDED")
    if status != "completed":
        category = "STILL_RUNNING"
        action = "Wait for a completed job status; do not infer success or failure."
    elif conclusion == "success":
        category = "JOB_SUCCESS_ONLY"
        action = "Check required checks and branch policies; one successful job is not full acceptance."
    elif conclusion in ("cancelled", "skipped"):
        category = "JOB_NOT_EXECUTED"
        action = "Investigate cancellation/skip conditions before an authorized rerun."
    elif conclusion in ("failure", "timed_out") and not steps and not aggregate:
        category = "NO_JOB_STEP_EVIDENCE"
        action = "Read the CI provider run summary and check runner scheduling, account limits and billing; root cause unknown. Do not edit application code from this record."
    else:
        matches = [(name, hint) for name, pattern, hint in RULES if pattern.search(aggregate)]
        if matches:
            category, action = matches[0]
        else:
            category, action = ("UNCLASSIFIED_FAILURE", "Collect actual failed-step status and redacted logs before attempting any fix.")
    return {
        "schema_version": "ci-recovery-v1",
        "status": "DIAGNOSIS_ONLY",
        "category": category,
        "evidence_level": "LOG_PATTERN" if category in {r[0] for r in RULES} else "STATUS_METADATA",
        "failed_steps": sum(s.get("conclusion") in ("failure", "timed_out") for s in steps or []),
        "steps_reported": len(steps or []),
        "safe_next_action": action,
        "repair_candidate": category in {"TEST", "BUILD", "DEPENDENCY", "WORKFLOW_CONFIG"},
        "repair_authorized": False,
        "root_cause_verified": False,
        "provider_requests": 0,
        "code_modified": False,
        "input_sha256": digest,
    }


def diagnose_ci_file(path: Path) -> dict[str, Any]:
    if not path.is_file() or path.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError("INVALID_CI_INPUT_FILE")
    data = path.read_bytes()
    if len(data) > MAX_INPUT_BYTES:
        raise ValueError("CI_INPUT_TOO_LARGE")
    try:
        record = json.loads(data)
    except (UnicodeError, ValueError, RecursionError):
        raise ValueError("INVALID_CI_INPUT_JSON") from None
    return diagnose_ci(record, digest=hashlib.sha256(data).hexdigest())
