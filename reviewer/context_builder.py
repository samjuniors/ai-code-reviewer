"""Rich, bounded, secret-safe review context builder for AI code review.

Extends the core Git diff reader with unified context lines, bounded
surrounding file excerpts (with symlink-escape denial), repository guidance
files (AGENTS.md / CLAUDE.md / .ai-code-reviewer.md), and static pre-checks.
No repository code is executed and no network request is made.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from .analyzers import run_analyzers
from .experiment import ExperimentBlocked, _sensitive
from .gitdiff import DiffSnapshot, GitReviewError, _git, _resolve, parse_unified_diff
from .policy import TaskPolicy, check_task_scope
from .rules import check_added_lines

Scope = Literal["commit", "staged", "unstaged", "worktree"]
GUIDANCE_FILES = ("AGENTS.md", "CLAUDE.md", ".ai-code-reviewer.md")
DEFAULT_MAX_DIFF_BYTES = 80_000
MAX_DIFF_BYTES_CAP = 200_000
DEFAULT_MAX_CONTEXT_CHARS = 24_000
MAX_CONTEXT_CHARS_CAP = 60_000
MAX_GUIDANCE_CHARS = 4_000
MAX_FILE_EXCERPT_CHARS = 4_000
MAX_FILES_IN_CONTEXT = 8
DIFF_OPTIONS = ("diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--no-color")


@dataclass(frozen=True)
class ReviewContext:
    scope: Scope
    base_sha: str
    head_sha: str
    diff_sha256: str
    changed_paths: tuple[str, ...]
    untracked_paths: tuple[str, ...]
    added_positions: frozenset[tuple[str, int]] = field(repr=False)
    diff_text: str = field(repr=False)
    file_context: tuple[tuple[str, str], ...] = field(repr=False)
    guidance: tuple[tuple[str, str], ...] = field(repr=False)
    static_findings: tuple[dict[str, Any], ...] = field(repr=False)
    criteria: tuple[str, ...] = field(repr=False)
    standards: tuple[str, ...] = field(repr=False)
    context_truncated: bool = False
    analyzer_results: tuple[dict[str, Any], ...] = field(default=(), repr=False)
    analyzer_findings: tuple[dict[str, Any], ...] = field(default=(), repr=False)

    def metadata(self) -> dict[str, Any]:
        return {
            "scope": self.scope,
            "base_sha": self.base_sha,
            "head_sha": self.head_sha,
            "diff_sha256": self.diff_sha256,
            "changed_paths": list(self.changed_paths),
            "untracked_paths_not_reviewed": list(self.untracked_paths),
            "diff_chars": len(self.diff_text),
            "file_context_count": len(self.file_context),
            "guidance_sources": [name for name, _ in self.guidance],
            "static_findings_count": len(self.static_findings),
            "analyzer_results": list(self.analyzer_results),
            "analyzer_findings_count": len(self.analyzer_findings),
            "criteria_count": len(self.criteria),
            "standards_count": len(self.standards),
            "context_truncated": self.context_truncated,
            "external_code_upload": "NOT_AUTHORIZED_BY_PLAN",
            "model_calls": 0,
            "status": "PLAN_ONLY",
        }


def _read_repo_file_safe(repo: Path, rel_path: str, max_bytes: int) -> str | None:
    """Read a regular file strictly inside repo; reject symlink escapes."""
    if "\x00" in rel_path or rel_path.startswith("/"):
        return None
    try:
        candidate = (repo / rel_path).resolve(strict=True)
    except OSError:
        return None
    if not candidate.is_relative_to(repo) or not candidate.is_file():
        return None
    try:
        data = candidate.read_bytes()
    except OSError:
        return None
    if len(data) > max_bytes or b"\x00" in data[:1024]:
        return None
    return data.decode("utf-8", "replace")


def _read_git_blob_safe(repo: Path, ref: str, rel_path: str, max_bytes: int) -> str | None:
    if "\x00" in rel_path or rel_path.startswith("/"):
        return None
    try:
        data = _git(repo, "show", f"{ref}:{rel_path}", max_bytes=max_bytes)
    except GitReviewError:
        return None
    if b"\x00" in data[:1024]:
        return None
    return data.decode("utf-8", "replace")


def _load_guidance(repo: Path, scope: Scope, head_sha: str) -> tuple[tuple[str, str], ...]:
    items: list[tuple[str, str]] = []
    remaining = MAX_GUIDANCE_CHARS
    for name in GUIDANCE_FILES:
        if remaining < 64:
            break
        text = (
            _read_git_blob_safe(repo, head_sha, name, max_bytes=min(remaining * 2, 16_000))
            if scope == "commit"
            else _read_repo_file_safe(repo, name, max_bytes=min(remaining * 2, 16_000))
        )
        if not text:
            continue
        clipped = text.strip()[:remaining]
        if clipped:
            items.append((name, clipped))
            remaining -= len(clipped)
    return tuple(items)


def _format_numbered_lines(text: str, focus_lines: set[int], radius: int = 12, max_chars: int = MAX_FILE_EXCERPT_CHARS) -> str:
    lines = text.split("\n")
    if not lines:
        return ""
    keep: set[int] = set()
    if focus_lines:
        for ln in sorted(focus_lines):
            start = max(1, ln - radius)
            end = min(len(lines), ln + radius)
            keep.update(range(start, end + 1))
    else:
        keep.update(range(1, min(len(lines), 40) + 1))
    out: list[str] = []
    prev = 0
    total = 0
    for idx in sorted(keep):
        if prev and idx > prev + 1:
            out.append("...")
        entry = f"{idx}: {lines[idx - 1]}"
        if total + len(entry) + 1 > max_chars:
            out.append("... (truncated)")
            break
        out.append(entry)
        total += len(entry) + 1
        prev = idx
    return "\n".join(out)


def read_diff_identity(
    repo: Path,
    *,
    scope: Scope = "commit",
    base: str | None = None,
    head: str | None = None,
    max_diff_bytes: int = DEFAULT_MAX_DIFF_BYTES,
) -> tuple[Path, str, str, str, tuple[str, ...], frozenset[tuple[str, int]]]:
    """Read immutable commit/worktree diff identity and added line positions without calling _sensitive."""
    if scope not in ("commit", "staged", "unstaged", "worktree"):
        raise ExperimentBlocked("invalid_review_scope")
    if type(max_diff_bytes) is not int or not 256 <= max_diff_bytes <= MAX_DIFF_BYTES_CAP:
        raise ExperimentBlocked("invalid_diff_budget")
    root = Path(repo).expanduser().resolve()
    if not root.is_dir():
        raise GitReviewError("REPO_NOT_FOUND")
    if scope == "commit":
        if not base or not head:
            raise ExperimentBlocked("base_and_head_required")
        base_sha = _resolve(root, base)
        head_sha = _resolve(root, head)
        if base_sha == head_sha:
            raise GitReviewError("base and head resolve to the same commit")
        diff_args: tuple[str, ...] = (base_sha, head_sha)
    else:
        head_sha = _resolve(root, "HEAD")
        base_sha = head_sha
        diff_args = {"staged": ("--cached",), "unstaged": (), "worktree": ("HEAD",)}[scope]
    try:
        zero_diff = _git(root, *DIFF_OPTIONS, "--unified=0", *diff_args, "--", max_bytes=max_diff_bytes)
        names = _git(root, *DIFF_OPTIONS, "--name-only", "-z", *diff_args, "--", max_bytes=MAX_DIFF_BYTES_CAP)
    except GitReviewError as exc:
        if "exceeds limit" in str(exc):
            raise ExperimentBlocked("diff_exceeds_budget") from exc
        raise
    paths = tuple(p.decode("utf-8", "surrogateescape") for p in names.split(b"\x00") if p)
    if not paths:
        raise ExperimentBlocked("no_changed_paths")
    added_lines = parse_unified_diff(zero_diff.decode("utf-8", "replace"), paths)
    diff_sha256 = hashlib.sha256(zero_diff).hexdigest()
    added_positions = frozenset((x.path, x.number) for x in added_lines)
    return root, base_sha, head_sha, diff_sha256, paths, added_positions


def build_review_context(
    repo: Path,
    *,
    scope: Scope = "commit",
    base: str | None = None,
    head: str | None = None,
    policy: TaskPolicy | None = None,
    max_diff_bytes: int = DEFAULT_MAX_DIFF_BYTES,
    max_context_chars: int = DEFAULT_MAX_CONTEXT_CHARS,
    unified: int = 3,
    analyzers: tuple[str, ...] = (),
    allow_repo_tools: bool = False,
    semgrep_config: Path | None = None,
    analyzer_timeout: int = 30,
) -> ReviewContext:
    """Build bounded, secret-checked review context for commit or worktree scopes."""
    if scope not in ("commit", "staged", "unstaged", "worktree"):
        raise ExperimentBlocked("invalid_review_scope")
    if type(max_diff_bytes) is not int or not 256 <= max_diff_bytes <= MAX_DIFF_BYTES_CAP:
        raise ExperimentBlocked("invalid_diff_budget")
    if type(max_context_chars) is not int or not 256 <= max_context_chars <= MAX_CONTEXT_CHARS_CAP:
        raise ExperimentBlocked("invalid_context_budget")
    if type(unified) is not int or not 0 <= unified <= 10:
        raise ExperimentBlocked("invalid_unified_context")

    root = Path(repo).expanduser().resolve()
    if not root.is_dir():
        raise GitReviewError("REPO_NOT_FOUND")

    untracked: tuple[str, ...] = ()
    if scope == "commit":
        if not base or not head:
            raise ExperimentBlocked("base_and_head_required")
        base_sha = _resolve(root, base)
        head_sha = _resolve(root, head)
        if base_sha == head_sha:
            raise GitReviewError("base and head resolve to the same commit")
        diff_args = (base_sha, head_sha)
    else:
        head_sha = _resolve(root, "HEAD")
        base_sha = head_sha
        diff_args = {"staged": ("--cached",), "unstaged": (), "worktree": ("HEAD",)}[scope]
        untracked_raw = _git(root, "ls-files", "--others", "--exclude-standard", "-z", max_bytes=MAX_DIFF_BYTES_CAP)
        untracked = tuple(p.decode("utf-8", "surrogateescape") for p in untracked_raw.split(b"\x00") if p)

    try:
        zero_diff = _git(root, *DIFF_OPTIONS, "--unified=0", *diff_args, "--", max_bytes=max_diff_bytes)
        ctx_diff = _git(root, *DIFF_OPTIONS, f"--unified={unified}", *diff_args, "--", max_bytes=max_diff_bytes)
        names = _git(root, *DIFF_OPTIONS, "--name-only", "-z", *diff_args, "--", max_bytes=MAX_DIFF_BYTES_CAP)
    except GitReviewError as exc:
        if "exceeds limit" in str(exc):
            raise ExperimentBlocked("diff_exceeds_budget") from exc
        raise

    paths = tuple(p.decode("utf-8", "surrogateescape") for p in names.split(b"\x00") if p)
    if not paths:
        raise ExperimentBlocked("no_changed_paths")

    added_lines = parse_unified_diff(zero_diff.decode("utf-8", "replace"), paths)
    snap = DiffSnapshot(
        base_sha=base_sha,
        head_sha=head_sha,
        diff_sha256=hashlib.sha256(zero_diff).hexdigest(),
        changed_paths=paths,
        added_lines=added_lines,
        diff_bytes=len(zero_diff),
    )

    static_findings = [f.as_dict() for f in check_added_lines(snap)]
    if policy:
        static_findings.extend(f.as_dict() for f in check_task_scope(paths, policy))

    criteria = policy.acceptance_criteria if policy else ()
    standards = policy.standards if policy else ()
    if max(len(criteria), len(standards)) > 20 or sum(map(len, criteria + standards)) > 4_000:
        raise ExperimentBlocked("task_context_exceeds_budget")

    diff_text = ctx_diff.decode("utf-8", "replace")
    guidance = _load_guidance(root, scope, head_sha)

    # Check diff, guidance, and task policy BEFORE building file excerpts or calling a model.
    if (
        _sensitive(zero_diff.decode("utf-8", "replace"))
        or _sensitive(diff_text)
        or _sensitive("\n".join(text for _, text in guidance))
        or _sensitive("\n".join(criteria + standards))
    ):
        raise ExperimentBlocked("detected_sensitive_material")

    truncated = False
    budget = max_context_chars - len(diff_text) - sum(len(text) for _, text in guidance)
    if budget < 0:
        raise ExperimentBlocked("diff_exceeds_budget")

    added_by_path: dict[str, set[int]] = {}
    for item in added_lines:
        added_by_path.setdefault(item.path, set()).add(item.number)

    file_context: list[tuple[str, str]] = []
    for path in paths[:MAX_FILES_IN_CONTEXT]:
        if budget < 128:
            truncated = True
            break
        raw = (
            _read_git_blob_safe(root, head_sha, path, max_bytes=64_000)
            if scope == "commit"
            else _read_repo_file_safe(root, path, max_bytes=64_000)
        )
        if not raw:
            continue
        excerpt = _format_numbered_lines(
            raw,
            added_by_path.get(path, set()),
            radius=12,
            max_chars=min(MAX_FILE_EXCERPT_CHARS, budget),
        )
        if not excerpt:
            continue
        if _sensitive(excerpt):
            raise ExperimentBlocked("detected_sensitive_material")
        file_context.append((path, excerpt))
        budget -= len(excerpt)
    if len(paths) > MAX_FILES_IN_CONTEXT:
        truncated = True

    added_positions = frozenset((x.path, x.number) for x in added_lines)
    analyzer_results: tuple[dict[str, Any], ...] = ()
    analyzer_findings: tuple[dict[str, Any], ...] = ()
    if analyzers:
        analyzer_results, analyzer_findings = run_analyzers(
            root,
            paths,
            added_positions,
            analyzers,
            allow_repo_tools=allow_repo_tools,
            semgrep_config=semgrep_config,
            timeout=analyzer_timeout,
        )

    return ReviewContext(
        scope=scope,
        base_sha=base_sha,
        head_sha=head_sha,
        diff_sha256=snap.diff_sha256,
        changed_paths=paths,
        untracked_paths=untracked,
        added_positions=added_positions,
        diff_text=diff_text,
        file_context=tuple(file_context),
        guidance=guidance,
        static_findings=tuple(static_findings),
        criteria=criteria,
        standards=standards,
        context_truncated=truncated,
        analyzer_results=analyzer_results,
        analyzer_findings=analyzer_findings,
    )
