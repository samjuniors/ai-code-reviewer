# Architecture — initial local implementation and proposed extensions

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
- `reviewer/rules.py`: three conservative static rules; no raw matching source text in outputs.
- `reviewer/policy.py`: optional explicit path-glob task scope; acceptance criteria are **not verified**.
- `reviewer/engine.py`: structured findings and deterministic sorting.
- `reviewer/cli.py`: local JSON / Markdown reporting and optional severity exit status.
- `benchmarks`: frozen inputs and **separate**, later evaluation outputs.

Proposed future modules include model adapters, reproducible evidence, redaction, task semantic analysis, safety-gated verification and authenticated GitHub integration.

## Data contract principles
Each finding should identify path, line/range, severity, reasoning, evidence source, confidence, and a verification status (unverified/static/reproduced). A report should identify exact Git base/head, reviewer version, run status, clock time, token/cost data if available and relevant permissions. Prototype schema: [result.schema.json](../benchmarks/evaluation/result.schema.json).

## Non-goals for the current local prototype
No central database, background daemon, browser UI, vendor API keys, installer, hosted dashboard, multi-agent swarm or auto-fix. Optional Orbit coordination must not be confused with the standalone review system.
