"""Local read-only MCP stdio adapter for multiple coding agents.

Implements the legacy MCP initialize/tools/list/tools/call flow over JSON-RPC
newline-delimited stdio. No external MCP SDK, network calls or file writes.
Modern MCP clients can fall back to initialize when server/discover is absent.

Security boundary: an explicit allowed project root is required and fixed at startup.
This server does not expose the local-model command or an arbitrary shell tool.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, BinaryIO, TextIO

from . import __version__
from .engine import review
from .experiment import MAX_ALLOWED_CHARS, ExperimentBlocked, prepare_packet
from .agent_review import AgentReviewError, validate_agent_findings
from .gitdiff import GitReviewError
from .policy import PolicyError, load_policy
from .ci_recovery import diagnose_ci
from .fix_cycle import FixCycleError, plan_repairs, recheck_fixes
from .worktree import review_worktree

MAX_REQUEST_BYTES = 32_768
MAX_RESULT_BYTES = 100_000
PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18")

COMMON_PROPERTIES = {
    "base": {"type": "string", "description": "Base Git commit or ref"},
    "head": {"type": "string", "description": "Head Git commit or ref"},
    "repo": {"type": "string", "description": "Repository path within the configured allowed root; default is root"},
    "policy": {"type": "string", "description": "Optional task policy JSON path within the allowed root"},
}
TOOLS = [
    {
        "name": "code_review_static",
        "description": (
            "Read-only, local static heuristics over two Git commits. Never runs repository "
            "code or calls an LLM. A clear result does NOT establish correctness."
        ),
        "inputSchema": {
            "type": "object", "properties": {
                **COMMON_PROPERTIES,
                "max_diff_bytes": {"type": "integer", "minimum": 1, "maximum": 200000},
            },
            "required": ["base", "head"], "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
    },
    {
        "name": "code_review_plan_ai",
        "description": (
            "Prepare a metadata-only plan for contextual versus independent review. "
            "No source or task text in the output; NO model call, code upload or agent spawning."
        ),
        "inputSchema": {
            "type": "object", "properties": {
                **COMMON_PROPERTIES,
                "mode": {"type": "string", "enum": ["single", "paired"]},
                "max_input_chars": {"type": "integer", "minimum": 100, "maximum": 60000},
            },
            "required": ["base", "head"], "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
    },
    {
        "name": "code_review_orbit_gate",
        "description": (
            "Return a conservative, read-only REVIEW evidence packet for an Orbit task. "
            "Does NOT update Orbit ledgers, approve work, or certify a clean diff."
        ),
        "inputSchema": {
            "type": "object", "properties": {
                **COMMON_PROPERTIES,
                "task_id": {"type": "string", "maxLength": 128},
            },
            "required": ["base", "head"], "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
    },
    {
        "name": "code_review_validate_agent_findings",
        "description": (
            "Validate host-authored findings against exact pinned Git diff lines, "
            "without running models, tests or code. Grounded locations do NOT "
            "prove a defect or authorize a fix, approval or merge."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                **COMMON_PROPERTIES,
                "review_report": {"type": "object", "description": "Host-authored record with immutable SHAs, diff_sha256, role and findings"},
                "max_input_chars": {"type": "integer", "minimum": 100, "maximum": 60000},
            },
            "required": ["base", "head", "review_report"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
    },
    {
        "name": "code_review_worktree",
        "description": "Read-only static review of staged, unstaged or combined tracked changes. Reports untracked filenames but does NOT inspect their contents.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo": {"type": "string"},
                "scope": {"type": "string", "enum": ["staged", "unstaged", "all"]},
                "policy": {"type": "string"},
                "max_diff_bytes": {"type": "integer", "minimum": 1, "maximum": 200000},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
    },
    {
        "name": "code_review_fix_plan",
        "description": "Read-only, bounded fix handoff plan from a static review report. No agent is spawned, no changes are made.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "review_report": {"type": "object", "description": "Earlier code_review_static result"},
                "attempt": {"type": "integer", "minimum": 0, "maximum": 3},
                "max_attempts": {"type": "integer", "minimum": 0, "maximum": 3},
            },
            "required": ["review_report"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
    },
    {
        "name": "code_review_fix_recheck",
        "description": "Read-only recheck of known static patterns at a descendant commit; never certifies a fix.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "review_report": {"type": "object"},
                "repo": {"type": "string"},
                "new_head": {"type": "string"},
                "behavior_evidence": {
                    "type": "array", "maxItems": 40,
                    "items": {"type": "object"},
                    "description": "Optional caller-reported symptom observations for the original and candidate commits",
                },
            },
            "required": ["review_report", "new_head"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
    },
    {
        "name": "code_review_ci_triage",
        "description": "Classify caller-supplied CI status/log evidence; no GitHub API call, code change or workflow rerun.",
        "inputSchema": {
            "type": "object",
            "properties": {"ci_record": {"type": "object"}},
            "required": ["ci_record"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
    },
]


class InputError(Exception):
    """Untrusted MCP request fails validation."""


def _path(root: Path, candidate: str | None) -> Path:
    root_resolved = root.resolve()
    if candidate is None:
        return root_resolved
    if not isinstance(candidate, str) or not candidate or len(candidate) > 2048:
        raise InputError("INVALID_PATH")
    resolved = (root_resolved / candidate).resolve(strict=False)
    if not resolved.is_relative_to(root_resolved):
        raise InputError("OUTSIDE_ALLOWED_ROOT")
    return resolved


def _request_args(args: Any, root: Path, *, tool: str) -> tuple[Path, str, str, Any]:
    if not isinstance(args, dict):
        raise InputError("INVALID_ARGUMENTS")
    allowed = {
        "code_review_static": {"base", "head", "repo", "policy", "max_diff_bytes"},
        "code_review_plan_ai": {"base", "head", "repo", "policy", "mode", "max_input_chars"},
        "code_review_orbit_gate": {"base", "head", "repo", "policy", "task_id"},
        "code_review_validate_agent_findings": {"base", "head", "repo", "policy", "review_report", "max_input_chars"},
    }[tool]
    if set(args) - allowed:
        raise InputError("UNKNOWN_ARGUMENTS")
    base, head = args.get("base"), args.get("head")
    if any(not isinstance(s, str) or not s or len(s) > 256 or s.startswith("-") for s in (base, head)):
        raise InputError("INVALID_GIT_REFS")
    repo = _path(root, args.get("repo"))
    if not repo.is_dir():
        raise InputError("REPO_NOT_FOUND")
    policy_path = _path(root, args["policy"]) if args.get("policy") is not None else None
    if policy_path is not None and not policy_path.is_file():
        raise InputError("POLICY_NOT_FOUND")
    policy = load_policy(policy_path) if policy_path else None
    return repo, base, head, policy


def _tool_call(name: Any, args: Any, root: Path) -> dict[str, Any]:
    if name not in {t["name"] for t in TOOLS}:
        raise InputError("UNKNOWN_TOOL")
    if name == "code_review_worktree":
        if not isinstance(args, dict) or set(args) - {"repo", "scope", "policy", "max_diff_bytes"}:
            raise InputError("INVALID_ARGUMENTS")
        cap = args.get("max_diff_bytes", 120_000)
        if type(cap) is not int or not 1 <= cap <= 200_000:
            raise InputError("INVALID_DIFF_LIMIT")
        scope = args.get("scope", "staged")
        if scope not in ("staged", "unstaged", "all"):
            raise InputError("INVALID_WORKTREE_SCOPE")
        target = _path(root, args.get("repo"))
        if not target.is_dir():
            raise InputError("REPO_NOT_FOUND")
        p = _path(root, args["policy"]) if args.get("policy") is not None else None
        if p is not None and not p.is_file():
            raise InputError("POLICY_NOT_FOUND")
        return review_worktree(target, scope, load_policy(p) if p else None, max_bytes=cap)
    if name in ("code_review_fix_plan", "code_review_fix_recheck", "code_review_ci_triage"):
        if not isinstance(args, dict):
            raise InputError("INVALID_ARGUMENTS")
        allowed = {
            "code_review_fix_plan": {"review_report", "attempt", "max_attempts"},
            "code_review_fix_recheck": {"review_report", "repo", "new_head", "behavior_evidence"},
            "code_review_ci_triage": {"ci_record"},
        }[name]
        if set(args) - allowed:
            raise InputError("UNKNOWN_ARGUMENTS")
        if name == "code_review_ci_triage":
            return diagnose_ci(args.get("ci_record"))
        if name == "code_review_fix_plan":
            return plan_repairs(args.get("review_report"), attempt=args.get("attempt", 0),
                                max_attempts=args.get("max_attempts", 2))
        new_head = args.get("new_head")
        if not isinstance(new_head, str) or not new_head or len(new_head) > 256 or new_head.startswith("-"):
            raise InputError("INVALID_GIT_REFS")
        target = _path(root, args.get("repo"))
        if not target.is_dir():
            raise InputError("REPO_NOT_FOUND")
        if "behavior_evidence" in args and not isinstance(args["behavior_evidence"], list):
            raise InputError("INVALID_BEHAVIOR_EVIDENCE")
        return recheck_fixes(target, args.get("review_report"), new_head,
                             behavior_evidence=args.get("behavior_evidence"))
    repo, base, head, policy = _request_args(args, root, tool=name)
    if name == "code_review_validate_agent_findings":
        cap = args.get("max_input_chars", MAX_ALLOWED_CHARS)
        if type(cap) is not int or not 100 <= cap <= 60_000:
            raise InputError("INVALID_PLAN_OPTIONS")
        return validate_agent_findings(
            repo, base, head, args.get("review_report"), policy, max_input_chars=cap,
        )
    if name == "code_review_static":
        cap = args.get("max_diff_bytes", 120_000)
        if type(cap) is not int or not 1 <= cap <= 200_000:
            raise InputError("INVALID_DIFF_LIMIT")
        return review(repo, base, head, policy, max_bytes=cap)
    if name == "code_review_plan_ai":
        mode = args.get("mode", "paired")
        cap = args.get("max_input_chars", MAX_ALLOWED_CHARS)
        if mode not in ("single", "paired") or type(cap) is not int or not 100 <= cap <= 60_000:
            raise InputError("INVALID_PLAN_OPTIONS")
        return prepare_packet(repo, base, head, policy, max_chars=cap).metadata(mode)
    task_id = args.get("task_id")
    if task_id is not None and (not isinstance(task_id, str) or len(task_id) > 128):
        raise InputError("INVALID_TASK_ID")
    result = review(repo, base, head, policy, max_bytes=120_000)
    findings = result["findings"]
    return {
        "schema_version": "orbit-review-evidence-v1",
        "status": "NEEDS_HUMAN_REVIEW" if findings else "NO_STATIC_FINDINGS_UNVERIFIED",
        "stage": "REVIEW",
        "task_id": task_id,
        "base_sha": result["base_sha"],
        "head_sha": result["head_sha"],
        "diff_sha256": result["diff_sha256"],
        "changed_paths": result["changed_paths"],
        "findings": findings,
        "findings_count": len(findings),
        "reviewer_mode": "local_static_only",
        "acceptance_criteria_verified": False,
        "review_accepted": False,
        "merge_authorized": False,
        "orbit_state_written": False,
        "next_action": "Human review and independent tests remain required; record evidence through authorized Orbit tools.",
    }


def _json_rpc_error(identifier: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": identifier, "error": {"code": code, "message": message}}


def _text_result(value: dict[str, Any], *, is_error: bool = False) -> dict[str, Any]:
    serialized = json.dumps(value, ensure_ascii=True, separators=(",", ":"))
    if len(serialized.encode("utf-8")) > MAX_RESULT_BYTES:
        raise InputError("RESULT_TOO_LARGE")
    return {
        "content": [{"type": "text", "text": serialized}],
        "structuredContent": value,
        "isError": is_error,
    }


def dispatch(message: Any, root: Path) -> dict[str, Any] | None:
    """Return JSON-RPC response, or None for a notification."""
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return _json_rpc_error(None, -32600, "Invalid Request")
    identifier = message.get("id")
    if "id" not in message:
        return None
    if type(identifier) not in (str, int):
        return _json_rpc_error(None, -32600, "Invalid Request")
    method = message.get("method")
    params = message.get("params", {})
    if not isinstance(method, str) or not isinstance(params, dict):
        return _json_rpc_error(identifier, -32602, "Invalid params")
    if method == "initialize":
        requested = params.get("protocolVersion")
        version = requested if requested in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
        result = {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "samjuniors-ai-code-reviewer", "version": __version__},
            "instructions": (
                "Read-only and project-root scoped. Static findings are hypotheses, never an Orbit "
                "approval. Does not expose model calls, code execution, network or write actions."
            ),
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        try:
            data = _tool_call(params.get("name"), params.get("arguments", {}), root)
            result = _text_result(data)
        except (InputError, PolicyError, GitReviewError, ExperimentBlocked, FixCycleError, ValueError) as exc:
            # Do not propagate detailed Git errors, model source, stderr or file contents.
            kind = exc.args[0] if isinstance(exc, (InputError, AgentReviewError, ExperimentBlocked)) and exc.args else type(exc).__name__
            result = _text_result({"status": "BLOCKED", "error_code": kind}, is_error=True)
        except Exception:
            result = _text_result({"status": "BLOCKED", "error_code": "INTERNAL_ERROR"}, is_error=True)
    else:
        return _json_rpc_error(identifier, -32601, "Method not found")
    return {"jsonrpc": "2.0", "id": identifier, "result": result}


def serve(inp: BinaryIO | None = None, out: TextIO | None = None, *,
          allowed_root: Path | None = None) -> None:
    source = inp if inp is not None else sys.stdin.buffer
    destination = out if out is not None else sys.stdout
    configured_root = allowed_root if allowed_root is not None else os.getenv("AICODE_REVIEW_ROOT")
    if not configured_root:
        raise ValueError("Explicit AICODE_REVIEW_ROOT is required")
    root = Path(configured_root).expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Configured review root is not a directory")
    while True:
        line = source.readline(MAX_REQUEST_BYTES + 1)
        if not line:
            break
        if len(line) > MAX_REQUEST_BYTES:
            # Drain the remainder of this oversized frame before reading the
            # next message. Otherwise trailing bytes could be parsed as a
            # second malformed request.
            if not line.endswith(b"\n"):
                while True:
                    tail = source.readline(MAX_REQUEST_BYTES + 1)
                    if not tail or tail.endswith(b"\n"):
                        break
            response = _json_rpc_error(None, -32600, "Request too large")
        else:
            try:
                request = json.loads(line)
                response = dispatch(request, root)
            except (ValueError, UnicodeDecodeError, RecursionError):
                response = _json_rpc_error(None, -32700, "Parse error")
        if response is not None:
            destination.write(json.dumps(response, ensure_ascii=True, separators=(",", ":")) + "\n")
            destination.flush()


def main() -> int:
    try:
        serve()
        return 0
    except (OSError, ValueError):
        # No tracebacks or paths on stdout: MCP transport must stay machine-readable.
        print("AI Code Reviewer MCP startup blocked: invalid review root", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
