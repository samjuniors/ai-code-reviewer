"""Read immutable Git commit diffs without executing checkout code."""
from __future__ import annotations
import hashlib
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from .model import AddedLine

MAX_DIFF_BYTES = 2_000_000
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")

class GitReviewError(Exception):
    """User-safe Git input or checkout failure."""

@dataclass(frozen=True)
class DiffSnapshot:
    base_sha: str
    head_sha: str
    diff_sha256: str
    changed_paths: tuple[str, ...]
    added_lines: tuple[AddedLine, ...]
    diff_bytes: int

def _git(repo: Path, *args: str, max_bytes: int = MAX_DIFF_BYTES) -> bytes:
    """Spool output to disk rather than buffering an unlimited diff in memory."""
    try:
        with tempfile.TemporaryFile() as temp:
            p = subprocess.run(
                ["git", "-C", str(repo), *args],
                # Neither retain nor buffer untrusted Git diagnostics.
                stdout=temp, stderr=subprocess.DEVNULL, timeout=40, check=False,
            )
            if p.returncode:
                # Git stderr may include attacker-controlled ref names, file
                # paths, configuration values or credentials. Never surface it.
                raise GitReviewError("GIT_COMMAND_FAILED")
            size = temp.tell()
            if size > max_bytes:
                raise GitReviewError(f"Git output ({size} bytes) exceeds limit ({max_bytes} bytes)")
            temp.seek(0)
            return temp.read()
    except FileNotFoundError as exc:
        raise GitReviewError("git executable not found") from exc
    except subprocess.TimeoutExpired as exc:
        raise GitReviewError("git command timed out") from exc

def _resolve(repo: Path, reference: str) -> str:
    if not reference or reference.startswith("-"):
        raise GitReviewError("invalid Git commit reference")
    sha = _git(repo, "rev-parse", "--verify", "--end-of-options",
               f"{reference}^{{commit}}", max_bytes=256).decode().strip()
    if not re.fullmatch(r"[0-9a-f]{40,64}", sha):
        raise GitReviewError("Git returned an invalid commit SHA")
    return sha

def parse_unified_diff(text: str, changed_paths: tuple[str, ...] | None = None) -> tuple[AddedLine, ...]:
    """Parse added lines, matching Git NUL-delimited paths to each diff section.

    Git quotes tabs, control bytes and non-ASCII filenames in textual patches.
    The canonical --name-only -z paths avoid silently dropping those lines.
    """
    added: list[AddedLine] = []
    path: str | None = None
    new_line: int | None = None
    section = 0
    # Git patch records are LF-delimited. str.splitlines() also splits source
    # content at U+0085/U+2028/U+2029, vertical tab and embedded CR, which
    # can make an added line disappear or corrupt subsequent line numbers.
    for line in text.split("\n"):
        if line.startswith("diff --git "):
            new_line = None
            if changed_paths is None:
                path = None
            else:
                if section >= len(changed_paths):
                    raise GitReviewError("DIFF_PATH_COUNT_MISMATCH")
                path = changed_paths[section]
                section += 1
        elif line.startswith("@@ "):
            found = HUNK.match(line)
            new_line = int(found.group(1)) if found and path is not None else None
        elif new_line is not None and path is not None:
            # An added source line starting with ++ appears as +++ in the diff.
            if line.startswith("+"):
                added.append(AddedLine(path, new_line, line[1:]))
                new_line += 1
            elif line.startswith(" "):
                new_line += 1
            elif line.startswith("-") or line.startswith("\\"):
                continue
            else:
                new_line = None
        elif line.startswith("+++ /dev/null"):
            path = None
        elif changed_paths is None and line.startswith("+++ b/"):
            path = line[6:]
    if changed_paths is not None and section != len(changed_paths):
        raise GitReviewError("DIFF_PATH_COUNT_MISMATCH")
    return tuple(added)

def snapshot(repo: Path, base: str, head: str, max_bytes: int = 500_000) -> DiffSnapshot:
    if not 1 <= max_bytes <= MAX_DIFF_BYTES:
        raise GitReviewError(f"max_bytes must be between 1 and {MAX_DIFF_BYTES}")
    repo = repo.expanduser().resolve()
    base_sha, head_sha = _resolve(repo, base), _resolve(repo, head)
    if base_sha == head_sha:
        raise GitReviewError("base and head resolve to the same commit")
    options = ("diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--no-color")
    diff = _git(repo, *options, "--unified=0", base_sha, head_sha, "--", max_bytes=max_bytes)
    names = _git(repo, *options, "--name-only", "-z", base_sha, head_sha, "--", max_bytes=MAX_DIFF_BYTES)
    paths = tuple(p.decode("utf-8", "surrogateescape") for p in names.split(b"\x00") if p)
    return DiffSnapshot(base_sha, head_sha, hashlib.sha256(diff).hexdigest(), paths,
                        parse_unified_diff(diff.decode("utf-8", "replace"), paths), len(diff))
