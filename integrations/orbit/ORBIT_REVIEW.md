# Optional Orbit ↔ Code Reviewer handoff

Orbit is the **coordinator**, and the standalone Code Reviewer is an **independent
MCP tool server**. They are separate installations, repositories and sources
of authority. No dependency on Orbit, Orbit SQLite, or a specific coding host
is required to run the reviewer.

## Before enabling

- Install and authenticate Orbit from its own verified release, separately
  from an owner-approved installation of the reviewer.
- Connect both MCP servers to the same host (Codex, Claude Code, Antigravity,
  or another MCP-compatible coding agent). Confirm both actually expose tools.
- Scope reviewer startup with `AICODE_REVIEW_ROOT` to one project or
  disposable fixture. The reviewer refuses paths escaping that root.
- Follow Orbit host permission prompts; neither MCP tool is permission to merge
  or to install missing dependencies.

## Integration flow — no automatic writes

1. Orbit gathers the task's acceptance criteria and pinned Git base/head.
2. The host calls independent reviewer tool `code_review_orbit_gate`.
3. The reviewer inspects committed changes using **local static heuristics**.
4. The response carries `schema_version: orbit-review-evidence-v1`, `task_id`,
   base/head SHAs, diff hash, changed paths, and static findings.
5. A finding yields `NEEDS_HUMAN_REVIEW`; no static finding yields
   `NO_STATIC_FINDINGS_UNVERIFIED`. **Neither outcome means APPROVED.**
6. The host and authorized Orbit tools decide how to store evidence in the
   Orbit task ledger and whether to request a separate expert review.
7. After independent real tests and human acceptance, Orbit can record a
   separate reviewed/approved status using its own permitted tools.

## Safety guarantees of the adapter

- No Orbit database import, task mutation, tool-to-tool automation, fix, merge,
  PR comment, external API call, or local-model invocation.
- Every response has `orbit_state_written: false`,
  `review_accepted: false`, `merge_authorized: false`, and
  `acceptance_criteria_verified: false`.
- A native **synthetic** Windows Codex + Orbit dual-MCP handoff has now been
  tested (see the evidence below). This does **not** verify production Orbit
  task-ledger persistence, approval, or other coding-agent hosts.
- The reviewer is an **optional specialist**; Codex, Claude Code and
  Antigravity can call it without Orbit.

## Example host prompt

Review the current task with both installed MCP servers. Use the independent
`code_review_orbit_gate` tool for committed base/head SHAs; show its findings
and UNVERIFIED fields. Do not change any Orbit checkpoint or approve the task
until I separately authorize that action.

## Optional fix/CI workflow (v0.2 draft)

After `code_review_static`, Orbit can ask the host to invoke `code_review_fix_plan` with the exact structured static review report. This returns safe fix guidance and a bounded attempt count, **not permission to edit**. Orbit assigns the actual coding fix only through its own approved host-native specialist lifecycle. After a genuine fix commit and real approved tests, call `code_review_fix_recheck`. Never mark REVIEW_ACCEPTED from a static pattern disappearing.

For CI evidence the host may call `code_review_ci_triage`, passing a restricted JSON status/steps/log record. If the job failed before any steps, report infrastructure or configuration **unverified** and investigate GitHub runner/billing/permissions through the owner's authorized provider UI; do not edit application code without evidence. All commands operate without an Orbit dependency or side effects. See `docs/REPAIR_AND_CI.md`.

## Windows dual-MCP acceptance — disposable scope only (2026-11-18)

At reviewer commit `dbbe6d127c2a548aa9d634bf10cfe6a774c59304`,
Codex CLI `0.166.0` on Windows invoked both reviewer and a locally
available Orbit Core v`0.31.0` server in a single read-only agent session:

- `code_review_orbit_gate` returned `NO_STATIC_FINDINGS_UNVERIFIED`.
- Orbit `orbit_project_scan` found no prior synthetic checkpoint.
- Orbit `orbit_project_checkpoint` returned `PREVIEW_ONLY` and preserved
  unverified reviewer evidence without writing a checkpoint.
- In a separately authorized **synthetic-only** session, the Orbit checkpoint
  was saved under `_AIReviewer-Orbit-Handoff-20261118/.orbit/STATE.md`,
  then read back by `orbit_project_scan`. The file digest matched Orbit's
  reported revision `0cb70eadd5aaf16e56d2b7c130d1c00bdf5fe19b84d3a3836989e681876b275a`.
  The gate was `IN_PROGRESS`, not approved.

Orbit's database path and allowed project roots were overridden to disposable
QA paths, with its updater disabled. The user's production Orbit memory,
workspaces, and agent configuration were not used or modified. Codex communicated
the review metadata between two independent servers; the reviewer made no
direct Orbit call and did not authorize a review or code change. This is
**not** acceptance of production ledgers, cross-host upgrades or autonomous
repair, and it does not supersede CI or live model/accuracy gates.
