"""Opt-in, read-only pre-push guard. Does not install hooks or contact remotes.

Git supplies update rows on stdin; checks are evaluated against local immutable
Git commits. New refs require an explicitly pinned base instead of guessing.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any, Callable

SHA = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
MAX_INPUT_CHARS = 64_000
MAX_UPDATES = 64
MAX_REF_LENGTH = 1024


class PushGuardError(ValueError):
    """Safe, deterministic pre-push validation error."""


def parse_push_input(text: str) -> list[tuple[str, str, str, str]]:
    if not isinstance(text, str) or len(text) > MAX_INPUT_CHARS or "\x00" in text:
        raise PushGuardError("INVALID_PUSH_INPUT")
    rows = [line for line in text.splitlines() if line.strip()]
    if len(rows) > MAX_UPDATES:
        raise PushGuardError("TOO_MANY_REFS")
    result = []
    for line in rows:
        parts = line.split()
        if len(parts) != 4:
            raise PushGuardError("INVALID_REF_ROW")
        local_ref, local_oid, remote_ref, remote_oid = parts
        if len(local_ref) > MAX_REF_LENGTH or len(remote_ref) > MAX_REF_LENGTH:
            raise PushGuardError("INVALID_REF_NAME")
        if not SHA.fullmatch(local_oid) or not SHA.fullmatch(remote_oid):
            raise PushGuardError("INVALID_GIT_OID")
        if len(local_oid) != len(remote_oid):
            raise PushGuardError("GIT_OID_LENGTH_MISMATCH")
        result.append((local_ref, local_oid, remote_ref, remote_oid))
    return result


def _git(repo: Path, *args: str) -> int:
    try:
        result = subprocess.run(["git", "-C", str(repo), *args],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise PushGuardError("GIT_CHECK_FAILED") from None
    return result.returncode


def _commit_exists(repo: Path, oid: str) -> bool:
    return _git(repo, "cat-file", "-e", f"{oid}^{{commit}}") == 0


def _ancestor(repo: Path, base: str, head: str) -> bool:
    return _git(repo, "merge-base", "--is-ancestor", base, head) == 0


def check_push(
    repo: Path,
    updates: str,
    *,
    new_branch_base: str | None = None,
    fail_on: str = "high",
    reviewer: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Return an honest local-only gate; do not perform a Git push.

    For a new branch the comparison base must be supplied explicitly; never
    assume HEAD~1. Force/non-fast-forward pushes always require separate action.
    """
    if fail_on not in ("none", "high", "medium"):
        raise PushGuardError("INVALID_SEVERITY_POLICY")
    if new_branch_base is not None and (
        not isinstance(new_branch_base, str) or not SHA.fullmatch(new_branch_base)
    ):
        raise PushGuardError("INVALID_EXPLICIT_BASE")
    repo = repo.expanduser().resolve()
    if not repo.is_dir() or _git(repo, "rev-parse", "--is-inside-work-tree") != 0:
        raise PushGuardError("INVALID_GIT_REPOSITORY")
    rows = parse_push_input(updates)
    if reviewer is None:
        from .engine import review as reviewer
    checked = []
    blocked = False
    for local_ref, local_oid, remote_ref, remote_oid in rows:
        zero_local = set(local_oid) == {"0"}
        zero_remote = set(remote_oid) == {"0"}
        item: dict[str, Any] = {
            "local_ref": local_ref,
            "remote_ref": remote_ref,
            "local_oid": local_oid,
            "remote_oid": remote_oid,
            "status": "BLOCKED",
            "findings_count": 0,
        }
        if zero_local:
            item["status"] = "SKIPPED_DELETION"
        elif local_oid == remote_oid:
            item["status"] = "SKIPPED_NO_CHANGES"
        elif not _commit_exists(repo, local_oid):
            item["reason"] = "LOCAL_COMMIT_NOT_AVAILABLE"
        elif zero_remote and new_branch_base is None:
            item["reason"] = "NEW_BRANCH_REQUIRES_EXPLICIT_BASE"
        else:
            base = new_branch_base if zero_remote else remote_oid
            if not _commit_exists(repo, base):
                item["reason"] = "BASE_COMMIT_NOT_AVAILABLE_FETCH_REQUIRED"
            elif not _ancestor(repo, base, local_oid):
                item["reason"] = "NON_FAST_FORWARD_OR_UNRELATED"
            else:
                try:
                    report = reviewer(repo, base, local_oid, max_bytes=200_000)
                    findings = report["findings"]
                    if not isinstance(findings, list):
                        raise ValueError("invalid reviewer result")
                    severe = {"high"} if fail_on == "high" else {"high", "medium"} if fail_on == "medium" else set()
                    item["base_sha"] = report["base_sha"]
                    item["head_sha"] = report["head_sha"]
                    item["diff_sha256"] = report["diff_sha256"]
                    item["findings_count"] = len(findings)
                    item["triggered_rules"] = sorted({f["rule_id"] for f in findings if f.get("severity") in severe})
                    if item["triggered_rules"]:
                        item["reason"] = "STATIC_SEVERITY_GATE"
                    else:
                        item["status"] = "NO_BLOCKING_STATIC_FINDINGS_UNVERIFIED"
                except Exception:
                    item["reason"] = "REVIEW_FAILED"
        if item["status"] == "BLOCKED":
            blocked = True
        checked.append(item)
    return {
        "schema_version": "prepush-v1",
        "status": "BLOCKED" if blocked else "NO_BLOCKING_STATIC_FINDINGS_UNVERIFIED",
        "fail_on": fail_on,
        "checks": checked,
        "remote_contacted": False,
        "code_written": False,
        "model_calls": 0,
        "code_safe_or_tested": False,
        "note": "Local static rules only; untracked and uncommitted work is not included in a pushed commit comparison.",
    }
