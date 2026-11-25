"""Optional explicit task-scope manifest; no semantic AI assertions."""
from __future__ import annotations
import fnmatch
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from .model import Finding

class PolicyError(Exception):
    """Invalid task-policy file."""

@dataclass(frozen=True)
class TaskPolicy:
    expected_paths: tuple[str, ...]
    forbidden_paths: tuple[str, ...]
    acceptance_criteria: tuple[str, ...]
    standards: tuple[str, ...] = ()

def _patterns(data: dict[str, Any], name: str) -> tuple[str, ...]:
    values = data.get(name, [])
    if not isinstance(values, list) or any(
        not isinstance(p, str) or not p.strip() or len(p) > 512 for p in values
    ):
        raise PolicyError(f"{name} must be an array of non-empty strings (max 512 characters each)")
    if len(values) > 100:
        raise PolicyError(f"{name} cannot contain over 100 entries")
    return tuple(values)

def load_policy(path: Path) -> TaskPolicy:
    try:
        if path.stat().st_size > 64_000:
            raise PolicyError("task policy exceeds 64KB")
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError, RecursionError):
        # Filesystem errors can echo private paths or injected filenames.
        raise PolicyError("INVALID_TASK_POLICY") from None
    if not isinstance(data, dict):
        raise PolicyError("task policy must be a JSON object")
    unknown = set(data) - {"expected_paths", "forbidden_paths", "acceptance_criteria", "standards"}
    if unknown:
        # Key strings come from untrusted JSON; do not echo them in reports.
        raise PolicyError("UNKNOWN_TASK_POLICY_KEYS")
    return TaskPolicy(_patterns(data, "expected_paths"),
                      _patterns(data, "forbidden_paths"),
                      _patterns(data, "acceptance_criteria"),
                      _patterns(data, "standards"))

def check_task_scope(changed_paths: tuple[str, ...], policy: TaskPolicy) -> list[Finding]:
    findings: list[Finding] = []
    for pattern in policy.forbidden_paths:
        for path in changed_paths:
            if fnmatch.fnmatchcase(path, pattern):
                findings.append(Finding(
                    "POL001", "high", "Changed path violates an explicit forbidden-path policy",
                    path, None, "Changed path matched a forbidden policy glob; pattern withheld",
                    "static_evidence",
                ))
    for pattern in policy.expected_paths:
        if not any(fnmatch.fnmatchcase(p, pattern) for p in changed_paths):
            findings.append(Finding(
                "POL002", "medium", "Expected change path is absent from the diff",
                None, None,
                "No changed path matched an expected policy glob; pattern withheld; human confirmation required",
                "static_evidence",
            ))
    return findings
