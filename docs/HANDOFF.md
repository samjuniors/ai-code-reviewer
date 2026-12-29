# Cross-agent development handoff — AI Code Reviewer

**Checkpoint:** 2026-12-29 (UTC / Asia/Kolkata). **Repository:** samjuniors/-ai-code-reviewer (private; remote redirects to `samjuniors/ai-code-reviewer`). **Stage:** active pre-release development; **NOT production-ready**. Git commits and live PR metadata remain authoritative.

## Read first

1. AGENTS.md and CLAUDE.md.
2. docs/HANDOFF_STATE.json and docs/CHECKPOINT_PROTOCOL.md.
3. docs/VERIFICATION.md, docs/DECISIONS.md, docs/ROADMAP.md, docs/RELEASE_CHECKLIST.md, docs/PRIVACY.md and SECURITY.md.
4. AGENT_REVIEW_EVIDENCE.md, REPAIR_AND_CI.md, ACTIONS_RUNNER_RECOVERY.md, ORBIT_HANDOFF.md and integrations/README.md.

## Live branch and PR state (checked 2026-12-29)

- `main`: `d3da75753814d59a32b0b6bf7b1ef6234a298b1e` (previous stack consolidated at `7871ce2`, CI run `#52520947546` green; `d3da757` CI run `#52521290001` green).
- Open draft PR **`#14`** (`feat/phase1-ai-review-core` @ `c60eab929d51e1157329aed2265ff1a938f621da`, hosted CI run `#52529254977` **success**): Phase 1 two-stage AI review core + upgraded Claude Code plugin `/ai-code-reviewer:review`.
- Active draft feature branch: **`feat/phase2-static-analyzers`** (branched from `feat/phase1-ai-review-core` `c60eab9`; adds opt-in external static analyzer wrappers + standalone `analyze` CLI).
- Repository remains private, unlicensed (`0.1.0.dev0`), and NOT production-ready. No public visibility change, tag, license selection, paid model call, or external source upload is authorized.

## Product state and boundaries

- Python 3.11+ local-first standalone reviewer with deterministic Git/static checks, staged/unstaged tracked-worktree review, explicit task-scope policy, optional Ollama CLI experiment, host-authored finding grounding, repair/CI guidance, opt-in hook/PR examples, eight read-only MCP tools, a **two-stage BYOK AI review core (`ai-review`)**, **opt-in wrappers for already-installed external static analyzers (`analyze` / `ai-review --analyzers`)**, and a draft **Claude Code plugin bundle** (`integrations/claude/plugin/`) with isolated `finder`/`verifier` subagents and `/ai-code-reviewer:review`.
- The MCP server itself remains strictly read-only: it does not invoke an LLM, run external analyzers, edit source, execute project tests, write Orbit state, approve a review, or authorize a merge.
- External BYOK calls via `ai-code-reviewer ai-review` (`anthropic`, `openai-compat`, `ollama`) require explicit `--confirm-upload` (or `--confirm-share-with-local-model` for local Ollama/loopback), deny HTTP redirects, block detected secrets before sending, and are tested **offline with fake transports only** (zero live API calls run).
- External analyzers (`ruff`, `mypy`, `bandit`, `semgrep`, `gitleaks`, `eslint`, `tsc`, `go_vet`) are **strictly opt-in** (default off), never install tools, run with `shell=False` + timeouts + bounded output files, tag `in_diff` against canonical added lines, redact `gitleaks` matches, disable `semgrep` network downloads/metrics (local `--semgrep-config` required), and gate repo-config analyzers (`mypy`, `eslint`, `tsc`, `go_vet`) behind `--allow-repo-tools`.
- All AI and analyzer findings remain evidence/hypotheses. Exact SHA/diff/path/line grounding does not establish semantic correctness or a verified fix without tests.
- Orbit is optional. No production Orbit ledger or task state is mutated by the reviewer.
- No GitHub App, automated PR inline commenting, or measured CodeRabbit/Codex benchmark score exists yet.

## Latest code changes (on `feat/phase2-static-analyzers`)

- `reviewer/analyzers.py`: opt-in read-only wrappers for `ruff`, `mypy`, `bandit`, `semgrep`, `gitleaks`, `eslint`, `tsc`, and `go_vet` with `shell=False`, strict timeout + bounded temp spooling, symlink-escape rejection, secret redaction/scrubbing, `in_diff` tagging, honest `NOT_INSTALLED` / `SKIPPED_REQUIRES_TRUST` / `SKIPPED_NO_CONFIG` reporting, and `format_analyzer_markdown()`.
- `reviewer/context_builder.py`: added `read_diff_identity()` helper (skips `_sensitive()` so standalone `analyze` lets `gitleaks` find and redact secrets), plus optional `analyzers`, `allow_repo_tools`, `semgrep_config`, and `analyzer_timeout` parameters on `build_review_context()` and `analyzer_results` / `analyzer_findings` fields on `ReviewContext`.
- `reviewer/ai_reviewer.py`: feeds `[BEGIN EXTERNAL ANALYZER EVIDENCE]` into both Finder and Verifier prompts, includes `analyzer_results` / `analyzer_findings` in reports, and renders `## External analyzers` in Markdown output.
- `reviewer/cli.py`: added standalone `analyze` subcommand (zero AI calls) and `--analyzers` / `--allow-repo-tools` / `--semgrep-config` / `--analyzer-timeout` flags on `ai-review`.
- `integrations/claude/plugin/README.md`: documented optional `analyze` and `--analyzers` CLI usage and repo-trust notes.
- `tests/test_analyzers.py`: 12 new offline tests covering all 8 parsers (including `go vet` stderr preamble JSON and `gitleaks` redaction), trust/config/symlink gates, deep-JSON recursion, timeout/output limits, `context_builder` + `ai_reviewer` integration, and `analyze` CLI → **190 total tests**.

## Verification (exact commits)

| Runtime | Target | Full suite | Fixture validator | Notes |
| --- | --- | --- | --- | --- |
| Linux / Python 3.12.16 (Git 2.56.1) | `feat/phase2-static-analyzers` (Phase 2 commit) | 190 run, 190 passed, 0 skipped, 0 failed | 10 pinned fixture metadata records passed | Full suite (`12.436s`, `-W error::ResourceWarning`); real `ruff 0.17.5` & `mypy 2.4.1` smoke test passed on disposable snippet |
| Linux / Python 3.12.16 (Git 2.56.1) | `feat/phase1-ai-review-core` (`c60eab9`, PR `#14`) | 178 run, 178 passed, 0 skipped, 0 failed | 10 pinned fixture metadata records passed | Hosted CI run `#52529254977` **success**; offline fake transports only |
| Linux / Python 3.12.16 (Git 2.56.1) | `main` (`7871ce2`) | 164 run, 164 passed, 0 skipped, 0 failed | 10 pinned fixture metadata records passed | Hosted CI run `#52520947546` green |
| Windows / Python 3.11/3.12/3.14 | `3d26a08` | 152 run, 151 passed, 1 skipped, 0 failed | 10 pinned fixture metadata records passed | Historical prior-head matrix; symlink skip on Windows |

- Release preflight (`python3 tools/release_preflight.py`) remains intentionally BLOCKED (`exit 3`: `0.1.0.dev0`, no license selected).
- **Live BYOK LLM calls** (`ai-review` against real Anthropic/OpenAI/Ollama APIs): **NOT RUN** (offline tests only).
- **Native Claude Code CLI** (`claude plugin validate`, `claude --plugin-dir`, `/ai-code-reviewer:review`): **NOT RUN** (`claude` CLI absent on this VM).
- Live `bandit`, `semgrep`, `gitleaks`, `tsc` binaries absent in VM (tested via fake runners); `eslint` & `go vet` verified via flag/output probe + fake runners.
- Windows matrix / wheel build have not yet been re-run on `feat/phase1-ai-review-core` or `feat/phase2-static-analyzers`.
- No Phase 3 GitHub PR commenting Action or Phase 4 CodeRabbit/Codex benchmark scores yet.

## Next safe work

1. Test `integrations/claude/plugin/` in a real Claude Code CLI session (`claude plugin validate ./integrations/claude/plugin`, `claude --plugin-dir ./integrations/claude/plugin`, and `/ai-code-reviewer:review` on a disposable repo).
2. With owner-approved API key/budget on a non-sensitive repo, test `ai-code-reviewer ai-review --plan` then live `ai-review --confirm-upload` (with and without `--analyzers auto`) and compare Finder-only vs. Finder+Verifier precision/noise.
3. Build Phase 3 (GitHub Action posting 1 sticky PR summary + deduplicated inline comments; test on a disposable repo, Issue `#8`).
4. Run the 10 pinned ReviewBench cases + clean controls against CodeRabbit/Codex to measure real detection & false-positive rates.
5. Owner reviews and merges draft PR `#14` and the draft Phase 2 PR when ready; owner selects license/version before any public release or tag.

## Session-close rule

Before switching agents, update docs/HANDOFF_STATE.json, docs/HANDOFF.md, docs/VERIFICATION.md and append to docs/SESSION_LOG.md. Record exact commit, branch, PR, test runtime/command/result, skips, hosted CI state, untested items and next action. Do not commit secrets, raw private logs, private model output or customer source. See CHECKPOINT_PROTOCOL.md.
