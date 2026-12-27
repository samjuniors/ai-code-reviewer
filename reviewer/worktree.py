"""Read-only staged and uncommitted Git review, including untracked-file warnings."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any
from .gitdiff import MAX_DIFF_BYTES, DiffSnapshot, GitReviewError, _git, _resolve, parse_unified_diff
from .policy import TaskPolicy, check_task_scope
from .rules import check_added_lines

OPTIONS = ("diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--no-color")


def review_worktree(repo: Path, scope: str = "staged", policy: TaskPolicy | None = None,
                    max_bytes: int = 250_000) -> dict[str, Any]:
    if scope not in ("staged", "unstaged", "all"):
        raise GitReviewError("INVALID_WORKTREE_SCOPE")
    if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_DIFF_BYTES:
        raise GitReviewError("INVALID_DIFF_LIMIT")
    repo = repo.expanduser().resolve()
    head = _resolve(repo, "HEAD")
    args = {"staged": ("--cached",), "unstaged": (), "all": ("HEAD",)}[scope]
    data = _git(repo, *OPTIONS, "--unified=0", *args, "--", max_bytes=max_bytes)
    names = _git(repo, *OPTIONS, "--name-only", "-z", *args, "--", max_bytes=MAX_DIFF_BYTES)
    paths = tuple(p.decode("utf-8", "surrogateescape") for p in names.split(b"\x00") if p)
    # Git diff does not include untracked-file contents; make this limitation visible.
    untracked_data = _git(repo, "ls-files", "--others", "--exclude-standard", "-z", max_bytes=MAX_DIFF_BYTES)
    untracked = tuple(p.decode("utf-8", "surrogateescape") for p in untracked_data.split(b"\x00") if p)
    snap = DiffSnapshot(head, head, hashlib.sha256(data).hexdigest(), paths,
                        parse_unified_diff(data.decode("utf-8", "replace"), paths), len(data))
    findings = [f.as_dict() for f in check_added_lines(snap)]
    if policy:
        findings.extend(f.as_dict() for f in check_task_scope(paths, policy))
    findings.sort(key=lambda f: (f["severity"] != "high", f["path"] or "", f["line"] or 0))
    return {
        "schema_version": "worktree-review-v1",
        "status": "COMPLETED",
        "mode": "read_only_static_worktree",
        "scope": scope,
        "head_sha": head,
        "diff_sha256": snap.diff_sha256,
        "diff_bytes": snap.diff_bytes,
        "changed_paths": list(paths),
        "untracked_paths_not_reviewed": list(untracked),
        "findings": findings,
        "worktree_modified": False,
        "acceptance_criteria_verified": False,
        "review_accepted": False,
        "caveats": [
            "Only tracked changes within the selected Git diff scope were examined.",
            "Untracked-file contents are NOT reviewed; filenames only are reported.",
            "Staged and unstaged changes can differ; use scope all for their combined tracked diff.",
            "No static findings does not mean safe, tested or ready to push.",
        ],
    }
