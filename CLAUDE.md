# Claude Code — project continuity

Start with [AGENTS.md](AGENTS.md), then this file and [docs/HANDOFF.md](docs/HANDOFF.md). The structured checkpoint is [docs/HANDOFF_STATE.json](docs/HANDOFF_STATE.json). Verify live Git refs and worktree state before editing.

## Current baseline (see docs/HANDOFF.md for exact latest SHA)

- Repository: `samjuniors/-ai-code-reviewer` (private, `0.1.0.dev0`, unlicensed, unreleased).
- Phases 1–3 (`ai-review` two-stage BYOK core, `analyze` external static analyzer wrappers, `pr-publish` sticky/deduplicated GitHub PR publisher, and `integrations/claude/plugin/`) are merged on `main`.
- Hosted GitHub Actions runs on `main` are green; release preflight remains `BLOCKED` on owner-selected version and license.
- `integrations/claude/plugin/` passes `claude plugin validate ./integrations/claude/plugin --strict --json`, while interactive `/ai-code-reviewer:review` sessions and live BYOK LLM / `pr-publish --publish` runs require explicit owner consent and remain `NOT_RUN`.

## Resume procedure

1. Run `git status --short`, `git branch --show-current`, `git rev-parse HEAD`, `git log -5 --oneline --decorate`, and check `gh pr list --state open`. Do not overwrite dirty state.
2. Read `docs/VERIFICATION.md`, `docs/REPAIR_AND_CI.md`, `docs/RELEASE_CHECKLIST.md`, `docs/PRIVACY.md`, and `SECURITY.md` before reusing claims.
3. Keep reviewer MCP tools read-only; never upload private source, incur model/API spend, merge PRs, change repo visibility, or select a license without explicit owner authorization.
4. Continue isolated Phase 4 benchmark evaluation, real-host QA (with consent), and cross-platform matrix verification on separate draft branches.

## Safe local development commands

- `python tools/validate_fixtures.py`
- `python -W error::ResourceWarning -m unittest discover -s tests -v`
- `python tools/release_preflight.py`
- `claude plugin validate ./integrations/claude/plugin --strict`

Release preflight is expected to exit `3` (`BLOCKED`) until the owner selects a publishable version and license. Local test success does not imply live model accuracy or hosted CI pass.

## Close the session

Follow `docs/CHECKPOINT_PROTOCOL.md`. Update `docs/HANDOFF_STATE.json`, `docs/HANDOFF.md`, `docs/VERIFICATION.md`, and `docs/SESSION_LOG.md` before handing off. Record exact branch, SHA, tests, skips, CI, blockers, uncommitted state, and next action.
