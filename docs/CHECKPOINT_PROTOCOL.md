# Persistent checkpoint protocol — ChatGPT ↔ Claude Code ↔ other agents

Purpose: allow an agent with **zero access to prior conversation context** to resume safely using only repository commits and approved issue/PR records. No agent has seamless access to another vendor's hidden chat/session state; code, decisions, evidence and work-in-progress must be written down.

## Resume (read-only first)

1. Confirm repository identity; inspect Git remote, current HEAD/branch, clean/dirty worktree, other worktrees, and unpublished commits. **Never reset or overwrite a dirty checkout**.
2. Read `AGENTS.md`, `CLAUDE.md` if relevant, `docs/HANDOFF.md` and dated `docs/HANDOFF_STATE.json`.
3. Compare tracked SHA refs with current GitHub heads and PR base relationships. An out-of-date checkpoint triggers a **reconciliation task**, not an automatic reset or force push.
4. Read acceptance evidence and blockers. Distinguish local PASS, CI PASS, synthetic MCP smoke, NOT_RUN, BLOCKED, and unknown. Re-run checks in a permitted checkout if dependencies exist.
5. Choose a bounded next task. State what will be changed, the explicit test gate, branch target and privacy/auth boundaries. Continue only within granted permissions.

## Before handing off (write a checkpoint)

Capture **all** of the following; never assume the next model remembers a prior chat:
- Date/time/timezone, current branch and exact HEAD SHA, base branch and relevant PR URL(s).
- What changed (files/commits) and why, links to issues and decisions, design boundaries, and *what was deliberately not changed*.
- Each verification with platform, interpreter/host version, command, exit code, PASS/FAIL/SKIP and which commit was tested; preserve small redacted log links if available. Mark *not run* plainly.
- Clean or dirty worktree; exact uncommitted file paths and a safe recovery plan. **Do not commit secrets or raw proprietary patches to handoff docs**. For local-only sensitive changes, record that they exist, owner-only storage location and who must authorize retrieval, not contents.
- Active blockers, waiting approvals, PR conflicts/divergence, known risks, next exact safe action and completion criteria.
- Disallowed scope and consent (billing, cloud code sharing, model costs, installation, write privileges, release).

Update `docs/HANDOFF_STATE.json` as the concise structured snapshot, `docs/HANDOFF.md` with human-readable **latest** state, `docs/SESSION_LOG.md` with append-only chronological facts, and relevant ADR/roadmap/architecture/release docs on change. Do not rewrite historical evidence as if it occurred on the new commit. Commit and push to a draft branch when authorized. In the final handoff message, give branch, SHA, PR, tests, blockers and a one-sentence next-agent instruction.

## Source-of-truth precedence

1. Immutable Git history and currently fetched PR/issue/CI metadata.
2. Reproducible source tests + timestamped, commit-scoped verification evidence.
3. Checked-in latest dated handoff and decisions.
4. Historical docs and conversations (helpful, but may be stale).

Conflicts are not resolved by whichever tool sounded confident. Note the discrepancy, investigate, and preserve both evidences. Keep private source, tokens, CI stderr, billing information and sensitive model outputs out of public or shared artifacts.

## Compact session-close template

```text
Checkpoint at YYYY-MM-DD HH:mm TZ
Repo / branch / head / upstream PR:
Goal / changes / exact commits:
Test evidence (command, environment, exit code, skipped):
Not run / blockers / risk:
Worktree clean? Uncommitted or private artifacts and owner-only recovery:
Decisions / permissions / scope:
Exact next step and acceptance criterion:
Release/merge authority: NOT GRANTED unless owner explicitly states otherwise
```

A handoff is **complete** when the next agent can reproduce the starting point, distinguish evidence from assumption, and continue without relying on previous conversation memory.
