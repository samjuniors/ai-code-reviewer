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
- No proof of live Orbit host acceptance exists yet. Do not report this
  interface as a tested Orbit Core integration until both actual MCP servers
  run in a supported host and the result is recorded.
- The reviewer is an **optional specialist**; Codex, Claude Code and
  Antigravity can call it without Orbit.

## Example host prompt

Review the current task with both installed MCP servers. Use the independent
`code_review_orbit_gate` tool for committed base/head SHAs; show its findings
and UNVERIFIED fields. Do not change any Orbit checkpoint or approve the task
until I separately authorize that action.
