# Claude Code — project continuity

Start with AGENTS.md, then this file and docs/HANDOFF.md. The structured checkpoint is docs/HANDOFF_STATE.json. Verify live Git refs and worktree state before editing.

## Current checkpoint — 2026-11-25

- Private repository: samjuniors/-ai-code-reviewer.
- Main feature branch / draft PR #12: feat/reviewer-agent-evidence, head f4de8ed0ae9148e15521d08d34b3d35809a22a25.
- PR #10's unique Unicode parser fix is included in PR #12 as cherry-pick f80782d; do not re-integrate or reset it.
- Latest changes: 70b25f3 closes rejected urllib HTTPError response bodies while preserving redirect denial; 11227c9 streams Git output under a hard byte cap and kills oversized producers; f4de8ed replaces the intermittent loopback 302 test with deterministic redirect-handler and opener-configuration checks.
- Windows full suite: 149 tests, 148 passed, 1 symlink-permission skip on each of Python 3.11.15, 3.12.10 and 3.14.5. Python 3.14 was run with ResourceWarning treated as an error. Ten pinned fixture metadata records validated.
- Hosted Actions run #45555633347 has runner_id=0 and zero steps. Earlier run #44273955874 explicitly reported a failed-payment-or-spending-limit scheduling restriction. Owner action is required.
- Release preflight is BLOCKED: development version and owner-selected license remain unset. No production readiness.

## Resume procedure

1. Run git status --short, git branch --show-current, git rev-parse HEAD, git log -5 --oneline --decorate, and inspect other worktrees. Do not overwrite dirty state.
2. Compare live PR #10/#11/#12/#13 refs to the checkpoint. The source fix from #10 is already present in #12; PR #10 remains a separate draft and its graph can still appear diverged because the fix was cherry-picked.
3. Read docs/VERIFICATION.md, docs/REPAIR_AND_CI.md, docs/RELEASE_CHECKLIST.md, docs/PRIVACY.md and SECURITY.md before reusing claims.
4. Next P0: wait for owner to resolve GitHub Actions billing/payment/spending restriction; then rerun workflow and verify a real runner and all steps. Do not modify billing or CI permissions as a workaround.
5. Continue synthetic Claude Code/Antigravity MCP acceptance in isolated, permission-scoped repositories. Do not upload private source or change persistent MCP configuration without owner consent.
6. Review product-quality gaps and benchmark design. No model call, private-source upload, paid spend, license change, merge, release or visibility change without explicit owner authorization.

## Safe local development commands

- python tools/validate_fixtures.py
- python -m unittest discover -s tests -v
- python tools/release_preflight.py

Last verified Windows runtimes and results are in docs/VERIFICATION.md. Release preflight is expected to exit 3 until the version and license are selected. Local test success does not imply hosted CI success.

## Close the session

Follow docs/CHECKPOINT_PROTOCOL.md. Update the shared repository checkpoint before handing back to ChatGPT or another agent. Record exact SHA, tests, skips, CI, blockers, uncommitted state and next action. Do not rely on hidden conversation memory.
