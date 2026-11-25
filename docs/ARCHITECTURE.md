# Architecture — initial local implementation and proposed extensions

> **Architecture update (2026-11-25):** The original v0.1 description below is historical. The active stacked draft PR #12 has additional read-only modules: `reviewer/worktree.py` (tracked edits), `reviewer/experiment.py` and `reviewer/ollama.py` (mock-tested AI protocol and opt-in local CLI), `reviewer/mcp_server.py` (eight read-only MCP operations), `reviewer/agent_review.py` (host-authored finding location grounding), `reviewer/fix_cycle.py` and `reviewer/ci_recovery.py` (guidance, not autonomous execution), and `reviewer/prepush.py` / `reviewer/pr_checks.py` (opt-in checks/examples). For true current architecture and limitations read [HANDOFF.md](HANDOFF.md) and [AGENT_REVIEW_EVIDENCE.md](AGENT_REVIEW_EVIDENCE.md). The Git reader streams output into a bounded temporary file and terminates oversized producers before the cap is exceeded. SEC001 covers private-key, AWS, selected GitHub and OpenAI token shapes, but is not exhaustive. MCP stdio returns a parse error for JSON recursion failures and continues serving the session; policy, CI-triage and saved-report loaders sanitize the same failure class. No real semantic defect verification, hosted PR bot, automated repair, or release is implemented.

The `reviewer/` Python package implements only a read-only deterministic baseline. It does **not** implement LLM review, semantic acceptance-criteria checks, cross-file bug reasoning, reproduction or fix verification. The production stack is still under evaluation.

## Candidate pipeline (future extensions are not implemented)

```text
CLI / GitHub Action (future)
   -> explicit access and cost policy
   -> diff + task context ingestion
   -> context resolver and redactor
   -> deterministic checks (opt-in, sandboxed where needed)
   -> model reviewer adapter(s)
   -> evidence attribution and uncertainty classification
   -> deduplication / severity selection
   -> human-readable + structured report
   -> optional fix-recheck (human-approved)
```

## Implemented modules
- `reviewer/gitdiff.py`: read-only immutable Git commit resolution, bounded diff snapshots and added-line parsing.
- `reviewer/rules.py`: three conservative static rule families; SEC001 detects private keys, AWS IDs and selected GitHub/OpenAI token formats without echoing matched source text.
- `reviewer/policy.py`: optional explicit path-glob task scope; acceptance criteria are **not verified**.
- `reviewer/engine.py`: structured findings and deterministic sorting.
- `reviewer/cli.py`: local JSON / Markdown reporting and optional severity exit status.
- `benchmarks`: frozen inputs and **separate**, later evaluation outputs.

Proposed future modules include model adapters, reproducible evidence, redaction, task semantic analysis, safety-gated verification and authenticated GitHub integration.

## Data contract principles
Each finding should identify path, line/range, severity, reasoning, evidence source, confidence, and a verification status (unverified/static/reproduced). A report should identify exact Git base/head, reviewer version, run status, clock time, token/cost data if available and relevant permissions. Prototype schema: [result.schema.json](../benchmarks/evaluation/result.schema.json).

## Non-goals for the current local prototype
No central database, background daemon, browser UI, vendor API keys, installer, hosted dashboard, multi-agent swarm or auto-fix. Optional Orbit coordination must not be confused with the standalone review system.

## Optional cross-agent boundary (development branch)

The independent `reviewer/mcp_server.py` exposes a legacy-handshake MCP stdio server (newline-delimited JSON-RPC) with static review, offline AI experiment planning and a conservative Orbit evidence packet. It imports only the existing local reviewer modules and Python standard library; no network or model client is started. Its required startup `AICODE_REVIEW_ROOT` fixes the filesystem access scope (missing root blocks startup) and rejects traversal/symlink escapes; request frames are bounded and JSON recursion failures are returned as parse errors without terminating the stdio session. Policy, CI-triage and saved-review JSON file loaders also fail closed on parser recursion errors. It never writes an Orbit task or approves a PR. Any coding agent that implements compatible local stdio MCP may connect. Host-specific example configs and a portable reviewer skill are under `integrations/` and `skills/`. Native interoperability tests are pending; specifications and example files are not proof of live-host compatibility.
