"""Read-only validation of externally authored coding-agent review findings.

An agent/host supplies hypotheses. The reviewer neither invokes an LLM nor
accepts semantic correctness: it only verifies that references are grounded
to a pinned committed Git diff and explicit caller-provided policy IDs.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .experiment import (
    MAX_ALLOWED_CHARS, MAX_RESPONSE_CHARS, ExperimentBlocked, _parse_response, prepare_packet,
)
from .policy import TaskPolicy

MAX_RECORD_BYTES = 30_000
HEX_DIGEST = re.compile(r"^[a-f0-9]{64}$")
GIT_SHA = re.compile(r"^[a-f0-9]{40}(?:[a-f0-9]{24})?$")
EXPECTED_KEYS = frozenset({
    "base_sha", "head_sha", "diff_sha256", "role", "findings",
})


class AgentReviewError(ValueError):
    """Safe errors without untrusted output, file paths or submitted text."""


def validate_agent_findings(
    repo: Path,
    base: str,
    head: str,
    record: Any,
    policy: TaskPolicy | None = None,
    *,
    max_input_chars: int = MAX_ALLOWED_CHARS,
) -> dict[str, Any]:
    """Validate a host-reported review without executing or approving anything.

    The host, not this tool, owns model authorization and invokes any coding
    agent. Results are unverified hypotheses even when their locations match.
    The caller must provide immutable SHAs and diff digest matching Git.
    """
    if not isinstance(record, dict) or set(record) != EXPECTED_KEYS:
        raise AgentReviewError("INVALID_AGENT_REVIEW_RECORD")
    if record["role"] not in ("contextual", "independent"):
        raise AgentReviewError("INVALID_AGENT_REVIEW_ROLE")
    if not isinstance(record["base_sha"], str) or not GIT_SHA.fullmatch(record["base_sha"]):
        raise AgentReviewError("INVALID_AGENT_REVIEW_SHA")
    if not isinstance(record["head_sha"], str) or not GIT_SHA.fullmatch(record["head_sha"]):
        raise AgentReviewError("INVALID_AGENT_REVIEW_SHA")
    if not isinstance(record["diff_sha256"], str) or not HEX_DIGEST.fullmatch(record["diff_sha256"]):
        raise AgentReviewError("INVALID_AGENT_REVIEW_HASH")
    if not isinstance(record["findings"], list) or len(record["findings"]) > 10:
        raise AgentReviewError("INVALID_AGENT_REVIEW_FINDINGS")

    try:
        encoded = json.dumps(record, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError, UnicodeError, RecursionError):
        raise AgentReviewError("INVALID_AGENT_REVIEW_RECORD") from None
    if len(encoded.encode("utf-8")) > MAX_RECORD_BYTES:
        raise AgentReviewError("AGENT_REVIEW_TOO_LARGE")

    # No code runs, no model is invoked, and no network is accessed.
    packet = prepare_packet(repo, base, head, policy, max_chars=max_input_chars)
    if (
        record["base_sha"] != packet.base_sha
        or record["head_sha"] != packet.head_sha
        or record["diff_sha256"] != packet.diff_sha256
    ):
        raise AgentReviewError("STALE_OR_MISMATCHED_AGENT_REVIEW")

    try:
        raw = json.dumps({"findings": record["findings"]}, ensure_ascii=False, allow_nan=False)
        if len(raw) > MAX_RESPONSE_CHARS:
            raise AgentReviewError("AGENT_REVIEW_TOO_LARGE")
        findings, rejected = _parse_response(raw, packet, record["role"])
    except (TypeError, UnicodeError, ValueError, RecursionError):
        raise AgentReviewError("INVALID_AGENT_REVIEW_FINDINGS") from None
    return {
        "schema_version": "agent-review-evidence-v1",
        "status": "GROUNDED_HOST_HYPOTHESES_UNVERIFIED" if findings else "NO_GROUNDED_HOST_HYPOTHESES_UNVERIFIED",
        "base_sha": packet.base_sha,
        "head_sha": packet.head_sha,
        "diff_sha256": packet.diff_sha256,
        "host_reported_role": record["role"],
        "role_isolation_verified": False,
        "model_invoked_by_reviewer": False,
        "source_uploaded_by_reviewer": False,
        "accepted_count": len(findings),
        "rejected_count": rejected,
        "findings": findings,
        "location_grounding_verified": True,
        "semantic_correctness_verified": False,
        "tests_run": False,
        "fix_applied": False,
        "review_accepted": False,
        "merge_authorized": False,
        "note": "Caller-supplied findings are hypotheses; location grounding is not defect verification.",
    }
