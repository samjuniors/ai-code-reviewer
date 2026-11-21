# Orbit planning / agent handoff

> **Agent-neutral continuation:** Orbit is optional; this file records historical Orbit-specific milestones. For ChatGPT ↔ Claude Code ↔ Codex handoffs, use [AGENTS.md](../AGENTS.md), [HANDOFF.md](HANDOFF.md), [CHECKPOINT_PROTOCOL.md](CHECKPOINT_PROTOCOL.md) and [HANDOFF_STATE.json](HANDOFF_STATE.json). These do not grant Orbit write permissions or reviewer acceptance.

**Project:** Independent AI Code Reviewer (working title).
**Stage:** Active pre-release development and competitive validation. **Authorization:** Owner approved starting development. Paid model calls, external source uploads, native-agent invocation, merging and releases still require appropriate consent/evidence.

## Sources of truth
- **GitHub:** versioned source, fixture metadata, tests and CI. Repository currently `samjuniors/-ai-code-reviewer` (leading hyphen in actual name).
- **Notion:** product research, decisions and validated learning ([research](https://app.notion.com/p/4114f681d4888170856ec07c7524e88c), [pilot study](https://app.notion.com/p/4114f681d488812493a0c93a83150487)).
- **Orbit:** optional planning, requirements and agent handoff; no persistent/runtime evidence was obtained from Orbit in this setup.
- **Task tracking:** optional later, after scope is approved; do not create duplicate status ledgers.

## Next bounded agent mission
1. Read `docs/EVALUATION.md`, `benchmarks/cases.json`, current CI and Notion study.
2. Confirm fixture integrity and reproduce metadata checks on a clean checkout.
3. Audit baseline reviewer availability and pricing before running anything costly.
4. Prepare a side-by-side pilot harness proposal, with immutable git snapshots and no secret leakage.
5. Return a status matrix: `READY`, `BLOCKED`, `NOT_RUN`, actual evidence.
6. Stop for owner authorization before installing reviewer binaries, sending code to hosted models, executing untrusted code or incurring costs.

## Acceptance
- No claims of review performance without actual baseline runs.
- No unapproved code/security installations, outbound code transfers or payments.
- Reporting preserves exact SHA and source links; a drifted live PR must not change the fixture.

## 2026-11-09 Development handoff

Work started in independent branch `dev/v0.1.0-local-reviewer`. The new local static reviewer is not an AI reviewer yet. Core modules are `reviewer/gitdiff.py`, `rules.py`, `policy.py`, `engine.py`, and `cli.py`. Follow `docs/DEVELOPMENT.md`. No Orbit Core runtime was invoked; the Orbit planning protocol is a process boundary only. Next action: confirm GitHub CI or diagnose no-step runner failure, complete reviewer source QA, then propose an opt-in LLM adapter with mock-provider tests. Preserve the frozen benchmark cases, privacy controls, and no-untrusted-code-execution rule. Do not merge or release without explicit review.

## 2026-11-09 EGM-inspired experiment checkpoint

The standalone reviewer branch now contains `reviewer/experiment.py`, `tests/test_experiment.py`, and CLI `plan-ai`. Contextual and independent roles get separate injected session IDs, not verified host-native Goldfish agents. The offline plan contains no diff/source text. External backends are blocked by default; no live provider exists. Inputs are bounded, obvious secrets are detected (not exhaustively), and model findings are accepted only if anchored to added diff lines and marked unverified. 14 new local mocked tests passed, but no full hosted CI pass. Next Orbit task is source QA and true native isolation verification, not adding dozens of agents. See [EGM experiment](EGM_EXPERIMENT.md). GitHub [draft PR #2](https://github.com/samjuniors/-ai-code-reviewer/pull/2) remains the implementation branch, with no merge or release. Actual Orbit Core runtime not invoked.

## Optional local Ollama provider checkpoint

`reviewer/ollama.py` implements an opt-in fixed-loopback Ollama adapter. The new `ai-review-local` command refuses to send code unless `--confirm-share-with-local-model` is specified; it has bounded source/output, timeout, no proxy or redirect following and returns only hypotheses. Twenty-three new offline tests passed on fake local transports, a temporary local HTTP test server and disposable Git fixtures. Real Ollama and native Orbit execution have NOT been tested; even a localhost endpoint does not guarantee a non-cloud model. Before any real model tests, confirm local model availability, permission, absence of confidential data and CI status. Do not merge/release the branch based on mocked results.

## 2026-11-09 Optional MCP interoperability implementation

A new stacked development branch `dev/v0.1.0-agent-interop` implements a standalone `reviewer/mcp_server.py` with three read-only tools: `code_review_static`, `code_review_plan_ai`, and `code_review_orbit_gate`. The last returns the `orbit-review-evidence-v1` contract with `orbit_state_written=false`, `review_accepted=false`, and `merge_authorized=false`. It does NOT call Orbit tools or modify `.orbit`/SQLite. Portable skill and host-specific Codex, Claude Code, Antigravity integration examples are in `skills/ai-code-review` and `integrations/`. The MCP tools are restricted to `AICODE_REVIEW_ROOT` and do not expose AI model calls. See `integrations/orbit/ORBIT_REVIEW.md`.

This is code and documentation in a draft interoperability branch. Native Orbit subagent/tool invocation, the full new test suite, private GitHub Actions, and all real coding host environments remain **UNVERIFIED**. Preserve the separation between the independent reviewer and Orbit orchestration; do not mark REVIEW_ACCEPTED from an MCP static result.

## 2026-11-09 Safe repair & CI recovery handoff (v0.2 draft)

On stacked branch `dev/v0.2.0-repair-ci-recovery`, the standalone reviewer now offers read-only `code_review_worktree`, `code_review_fix_plan`, `code_review_fix_recheck` and `code_review_ci_triage` in addition to earlier tools. Their output is never approval or a write to Orbit memory/task ledgers. Orbit should first collect actual Git SHA/CI step evidence, then route bounded fix tasks to a *host-authorized* coding agent, run approved tests via the host, request independent recheck, and record an honest CHECKPOINT. A CI failure with no steps/logs is `NO_JOB_STEP_EVIDENCE` and **not** automatically a code bug. Source code, secrets, approvals and release permissions remain within existing policy. These additions are NOT native-host tested, merged or released. Read `docs/REPAIR_AND_CI.md` and issue #1/#3.

## Verified native synthetic handoff — 18 November 2026

Earlier lines in this file describe historical, **not current**, acceptance.
At reviewer commit `30f01b4e03bcddf2d58d3ac282622507162b107b`,
Codex CLI 0.166.0 invoked both independent MCP servers on Windows:
`code_review_orbit_gate` returned `NO_STATIC_FINDINGS_UNVERIFIED`, Orbit
Core v0.31.0 `orbit_project_scan` accepted a synthetic workspace, and
`orbit_project_checkpoint` returned PREVIEW_ONLY. A separate, explicitly
authorized **synthetic-only** action saved and read back an IN_PROGRESS
checkpoint; file digest and Orbit revision matched. All Orbit storage and
trusted roots were overridden to disposable QA paths. No real Orbit ledger
or project was used, and the reviewer's own `orbit_state_written` and
`review_accepted` fields remained false.

This validates host-level interoperability with one Windows Codex setup,
not production acceptance, Claude/Antigravity or reviewer autonomy.
See draft [PR #10](https://github.com/samjuniors/-ai-code-reviewer/pull/10)
and [release gates](RELEASE_CHECKLIST.md).
