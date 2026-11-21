# Cross-agent development handoff — AI Code Reviewer

**Checkpoint:** 2026-11-21 (Asia/Kolkata). **Project:** `samjuniors/-ai-code-reviewer` (private). **Stage:** pre-release development; **NOT public or production-ready**. This is a source-controlled, agent-neutral continuity packet for ChatGPT ↔ Claude Code ↔ Codex ↔ Antigravity; not a runtime memory database.

## Read this first, in order

1. [AGENTS.md](../AGENTS.md) (binding agent process) and [CLAUDE.md](../CLAUDE.md) (Claude convenience).
2. [HANDOFF_STATE.json](HANDOFF_STATE.json) (machine-readable *dated* facts/refs) and [CHECKPOINT_PROTOCOL.md](CHECKPOINT_PROTOCOL.md).
3. [Architecture](ARCHITECTURE.md), [roadmap](ROADMAP.md), [decisions](DECISIONS.md), [verification](VERIFICATION.md), [release gates](RELEASE_CHECKLIST.md), [privacy](PRIVACY.md) and [security](../SECURITY.md).
4. Subsystem notes: [agent-finding evidence](AGENT_REVIEW_EVIDENCE.md), [CI/repair](REPAIR_AND_CI.md), [opt-in PR integration](PUSH_AND_PR.md), [Orbit boundary](ORBIT_HANDOFF.md), [native MCP setup](../integrations/README.md), and [benchmark/market](MARKET_VALIDATION.md).

## Current source topology (do not confuse default `main` with feature work)

```text
main
  └─ dev/v0.1.0-local-reviewer     draft PR #2
      └─ dev/v0.1.0-agent-interop  draft PR #4
          └─ dev/v0.2.0-repair-ci-recovery    draft PR #5
              └─ dev/v0.3.0-push-pr-gates    draft PR #7
                  └─ feat/review-evidence    draft PR #9
                      └─ feat/reviewer-quoted-path-hardening    draft PR #10
                          └─ feat/reviewer-public-beta-preflight draft PR #11
                              └─ feat/reviewer-agent-evidence   draft PR #12
                                  └─ docs/portable-agent-handoff-20261121 (this docs branch)
```

**Important topology qualification:** PR #10 was updated *after* PR #11/#12 diverged. As checked 2026-11-21, PR #10 head `900e64aca67e645b6322fd8e8d046245a1c50f59` and PR #12 head `be720885b327eea92145571d7f012a3a92b98152` are **diverged** (PR #10 has one commit absent from #12; PR #12 has five commits absent from #10). This diagram is the intended PR base stack, **not** a claim that latest heads are linear. Inspect live compares and resolve conflicts carefully. No existing draft PR has been merged into main as part of this handoff.

## Product state — factual

- Python 3.11+ local-first, standalone reviewer with deterministic Git/static checks, tracked staged/unstaged worktree scanning, explicit path-scope policy, optional Ollama CLI experiment and mock-tested independent AI-review protocol.
- Eight read-only MCP tools (see README / integrations). Agent-supplied hypotheses can be checked against exact base/head Git object IDs, diff SHA-256, changed path/added-line identity, allowed schema and bounded redaction; **semantic correctness is not established**.
- Opt-in pre-push hook and GitHub PR workflow are examples, **not enabled**. No hosted GitHub App/PR commenting, trustworthy autonomous fix-and-test loop, measured superior accuracy, cloud-model adapter or approved commercial release.
- Orbit Core is **optional** and independent: an evidence packet may be handed to an authorized host; the reviewer does not write Orbit state or grant merge approval.

## Tested / not tested (do not silently upgrade statuses)

- **Historical local Windows evidence:** at code commit `f5afe2e0e2423c5638db8f9eaf8831522a7d231b`, Python 3.12: 144 discovered, **143 passed, 1 skipped**, 0 failed; the skip was Windows symlink privilege limitation. Ten frozen benchmark **metadata** records validated (not accuracy scoring). Development wheel and sdist built, clean-wheel CLI and eight MCP tools present.
- **Historical native Codex:** 0.166.0 called `code_review_plan_ai` and `code_review_validate_agent_findings` on synthetic disposable Git source; location grounding succeeded, model correctness/approval stayed false. A separate synthetic Codex + Orbit Core 0.31.0 handoff was observed; **not a real-project review**.
- **Claude Code:** v2.1.307 was installed and attempted on 2026-11-19; retries prevented a completed MCP tool invocation, so native acceptance is **NOT VERIFIED**. Antigravity and realistic production quality remain **NOT VERIFIED**.
- **Hosted CI:** **BLOCKED**, not a code/test failure. GitHub annotation for private run #44273955874 said failed payments or insufficient spending cap prevented job scheduling; `runner_id=0`, zero executed steps. Owner diagnosis and remediation pending, followed by a real rerun.
- No tests were run by creation of this **docs-only checkpoint**. Newer commits must be tested separately.

## Next safe mission for the incoming agent

1. Re-read live GitHub PR #10 and #12, compare exact SHAs, inspect quoted-path hardening change and test coverage. Produce a **non-destructive** plan to bring the extra PR #10 change into the current top feature line without dropping PR #11/#12 protections; record what conflicts and what stays draft.
2. On an authorized clean Windows/Linux checkout, run fixture validator and complete unit suite; add regression tests only if justified, and capture complete results, versions and SHA. Local redacted evidence is not hosted CI.
3. When owner resolves Actions payment/cap issue, rerun *existing* workflow and verify actual runner, executed steps and tests. Do not change billing or permissions yourself.
4. Native Claude Code and Antigravity **synthetic** MCP acceptance using permission-scoped roots, no provider uploads of private code, no persistent config changes unless authorized.
5. Only after gates: benchmark semantic review against same pinned snapshots and clean controls; then plan scored comparison, verified repair loop, secure PR integration, licensing/pilot. Stop at owner approval for paid calls, new external uploads, release or high-impact actions.

## Handoff acceptance and ownership

Git commit + PR links are the durable source of code truth; this snapshot is a guide, **not a live mirror** of PR state. Before any write, reconcile newer remote refs and uncommitted changes; never force rewind others' branches. All public/licensing/payment/release decisions belong to the owner. End each session using [CHECKPOINT_PROTOCOL.md](CHECKPOINT_PROTOCOL.md) and [SESSION_LOG.md](SESSION_LOG.md). See [VERIFICATION.md](VERIFICATION.md) for claim standards.
