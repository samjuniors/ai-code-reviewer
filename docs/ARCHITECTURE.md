# Proposed architecture (design only)

No reviewer engine is implemented. Python stdlib currently validates benchmark metadata only; this **does not settle the production language/stack**.

## Candidate pipeline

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

## Proposed boundaries
- `src/cli`: local interface, safe defaults, no implicit uploads.
- `src/context`: Git diff and task/acceptance evidence, permission-checked.
- `src/reviewers`: model adapters, time/cost budgeting, prompts considered untrusted.
- `src/verification`: proof artifacts; no untrusted code execution without sandbox approval.
- `src/reporting`: structured findings and Markdown.
- `benchmarks`: frozen inputs, evaluation scripts and *separate* outputs.

Directories under `src/` are prospective, not functionality shipped today.

## Data contract principles
Each finding should identify path, line/range, severity, reasoning, evidence source, confidence, and a verification status (unverified/static/reproduced). A report should identify exact Git base/head, reviewer version, run status, clock time, token/cost data if available and relevant permissions. Prototype schema: [result.schema.json](../benchmarks/evaluation/result.schema.json).

## Non-goals for initial research phase
No central database, background daemon, browser UI, vendor API keys, installer, hosted dashboard, multi-agent swarm or auto-fix. Optional Orbit coordination must not be confused with the standalone review system.
