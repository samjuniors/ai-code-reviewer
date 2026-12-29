# Architecture and product decisions — living register

**Checkpoint 2026-11-21.** Decisions here are based on repository history and current approved project direction. Changes require an explicit new decision, rationale and tests; do not overwrite prior rationale.

| ID | Decision | Reason / boundary | Status |
| --- | --- | --- | --- |
| ADR-001 | AI Code Reviewer is a standalone repository and product; Orbit is optional. | Usable directly by coding hosts or CLI without an Orbit runtime, database or release dependency. | Accepted |
| ADR-002 | Local-first, read-only static/MCP core with exact Git evidence. | Small trusted access surface; no model calls, source edits, test execution or PR approvals from MCP. | Accepted for current prototype |
| ADR-003 | Separate host-authored AI hypotheses from reviewer-validated *location* evidence. | Grounding with SHA/diff/line does not prove semantics, role independence or fix correctness. | Implemented experimentally |
| ADR-004 | Human/host authorization for code writes, execution, installs, provider uploads, paid model calls and release actions. | Privacy, cost and supply-chain risk cannot be bypassed by agent prompts. | Accepted |
| ADR-005 | Opt-in Git hooks and GitHub workflow *examples* only. | No automatic installation, privileged `pull_request_target`, hosted secrets or unseen PR execution. | Current boundary |
| ADR-006 | Benchmark against identical immutable snapshots and negative controls before competitive claims. | Comparison without scored precision/recall/cost and false-alarm controls is misleading. | Required, NOT RUN |
| ADR-007 | No public source license or commercial distribution model yet. | Owner/legal decision outstanding; keep repo private, unmerged/unreleased. | BLOCKED on owner |
| ADR-008 | Store cross-agent continuity in committed, non-sensitive text and exact Git refs. | Conversations are not interoperable source of truth; dated snapshot requires live verification. | Adopted 2026-11-21 |

## Superseded / still-open choices

- Real model provider, hosted model adapter and its upload/consent/cost policy: **undecided**.
- Commercial license vs private-source commercial distribution vs open-source license: **owner decision**.
- Scored quality benchmark, native Claude/Antigravity acceptance, secure GitHub App/write workflow, automated fixing and reproduction: **not cleared**.
- Merge/release authorization, branch consolidation for current PR #10 divergence: **not granted**.

Linked source: [vision](VISION.md), [architecture](ARCHITECTURE.md), [privacy](PRIVACY.md), [evaluation](EVALUATION.md), [release](RELEASE_CHECKLIST.md).
