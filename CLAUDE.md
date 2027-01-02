# Claude Code — project continuity

Start with [AGENTS.md](AGENTS.md), then this file and [docs/HANDOFF.md](docs/HANDOFF.md). The structured checkpoint is [docs/HANDOFF_STATE.json](docs/HANDOFF_STATE.json). Verify live Git refs and worktree state before editing.

## Current baseline (see docs/HANDOFF.md for exact latest SHA)

- Repository: `samjuniors/ai-code-reviewer` (PUBLIC, `0.1.0`, MIT License).
- Phases 1–4 (`ai-review` two-stage BYOK core with chunked review, `analyze` 8 external static analyzer wrappers, `pr-publish` sticky/deduplicated GitHub PR publisher, ReviewBench harness, and `integrations/claude/plugin/`) are merged on `main`.
- Hosted GitHub Actions CI runs a 6-job cross-platform matrix (Linux `3.11`–`3.14`, Windows `3.12`, macOS `3.12`); release preflight passes metadata checks (`METADATA_COMPLETE_EXTERNAL_GATES_PENDING`, exit `0`).
- All 8 external analyzers, live `pr-publish --publish` on a private disposable PR, Gemini live `ai-review`, and live Claude Code `2.1.358` `/ai-code-reviewer:review` (Sonnet 5.6 and Opus 5.6) have passed. Remaining unscored benchmarks are tracked in `docs/EVALUATION.md`.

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

Release preflight returns exit `0` (`METADATA_COMPLETE_EXTERNAL_GATES_PENDING`) when version and license metadata are complete; external gates still require human evidence. Local test success does not imply live model accuracy or hosted CI pass.

## Close the session

Follow `docs/CHECKPOINT_PROTOCOL.md`. Update `docs/HANDOFF_STATE.json`, `docs/HANDOFF.md`, `docs/VERIFICATION.md`, and `docs/SESSION_LOG.md` before handing off. Record exact branch, SHA, tests, skips, CI, blockers, uncommitted state, and next action.
