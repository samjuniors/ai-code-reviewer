# Cross-agent development handoff — AI Code Reviewer

**Checkpoint:** 2026-12-29 (UTC / Asia/Kolkata). **Repository:** samjuniors/-ai-code-reviewer (private; remote redirects to `samjuniors/ai-code-reviewer`). **Stage:** active pre-release development; **NOT production-ready**. Git commits and live PR metadata remain authoritative.

## Read first

1. AGENTS.md and CLAUDE.md.
2. docs/HANDOFF_STATE.json and docs/CHECKPOINT_PROTOCOL.md.
3. docs/VERIFICATION.md, docs/DECISIONS.md, docs/ROADMAP.md, docs/RELEASE_CHECKLIST.md, docs/PRIVACY.md and SECURITY.md.
4. AGENT_REVIEW_EVIDENCE.md, REPAIR_AND_CI.md, ACTIONS_RUNNER_RECOVERY.md, ORBIT_HANDOFF.md and integrations/README.md.

## Live branch and PR state (checked 2026-12-29)

- `main`: `d3da75753814d59a32b0b6bf7b1ef6234a298b1e` (previous stack consolidated at `7871ce2`, CI run `#52520947546` green; all prior extra branches deleted).
- Active draft feature branch: **`feat/phase1-ai-review-core`** (branched from `main` `d3da757`; adds Phase 1 AI review engine + upgraded Claude Code plugin `/ai-code-reviewer:review`).
- Repository remains private, unlicensed (`0.1.0.dev0`), and NOT production-ready. No public visibility change, tag, license selection, paid model call, or external source upload is authorized.

## Product state and boundaries

- Python 3.11+ local-first standalone reviewer with deterministic Git/static checks, staged/unstaged tracked-worktree review, explicit task-scope policy, optional Ollama CLI experiment, host-authored finding grounding, repair/CI guidance, opt-in hook/PR examples, eight read-only MCP tools, a **two-stage BYOK AI review core (`ai-review`)**, and a draft **Claude Code plugin bundle** (`integrations/claude/plugin/`) with isolated `finder`/`verifier` subagents and `/ai-code-reviewer:review`.
- The MCP server itself remains strictly read-only: it does not invoke an LLM, edit source, execute project tests, write Orbit state, approve a review, or authorize a merge.
- External BYOK calls via `ai-code-reviewer ai-review` (`anthropic`, `openai-compat`, `ollama`) require explicit `--confirm-upload` (or `--confirm-share-with-local-model` for local Ollama/loopback), deny HTTP redirects, block detected secrets before sending, and are tested **offline with fake transports only** (zero live API calls run).
- All AI findings remain grounded hypotheses. Exact SHA/diff/path/line grounding does not establish semantic correctness or a verified fix without tests.
- Orbit is optional. No production Orbit ledger or task state is mutated by the reviewer.
- No GitHub App, automated PR inline commenting, multi-language external linter wrappers, or measured CodeRabbit/Codex benchmark score exists yet.

## Latest code changes (on `feat/phase1-ai-review-core`)

- `reviewer/context_builder.py`: rich, bounded, secret-checked context builder supporting `commit`, `staged`, `unstaged`, and `worktree` scopes; `--unified=3` hunk context; bounded surrounding file excerpts (with symlink-escape denial); repository guidance (`AGENTS.md`, `CLAUDE.md`, `.ai-code-reviewer.md`); static pre-check summary; and `metadata()` dry-run view.
- `reviewer/providers.py`: stdlib-only BYOK adapters (`AnthropicProvider`, `OpenAICompatProvider`, `OllamaProvider`) with HTTPS enforcement for non-loopback hosts, redirect denial, `HTTPError` body closure, response size/timeout caps, and sanitized errors that never echo API keys or payloads.
- `reviewer/ai_reviewer.py`: two-stage **Finder → Verifier → Grounder** pipeline reusing `experiment._parse_response` / `_safe_text`, stripping harmless JSON code fences, filtering false positives in the verifier pass, degrading honestly to `PARTIAL` / `FAILED_UNVERIFIED` when the verifier fails, and rendering clean UTF-8-safe Markdown (`format_ai_review_markdown`).
- `reviewer/cli.py`: new `ai-review` subcommand with `--scope`, `--provider`, `--model`, `--base-url`, `--api-key-env`, `--no-verifier`, `--plan`, `--confirm-upload`, `--confirm-share-with-local-model`, `--format {markdown,json}`, and `--fail-on`.
- `integrations/claude/plugin/`: added isolated read-only subagents `agents/finder.md` and `agents/verifier.md` (`disallowedTools: Write, Edit, NotebookEdit`, no unsupported plugin agent fields) and `/ai-code-reviewer:review` (`skills/review/SKILL.md`); updated plugin `README.md`.
- `tests/test_ai_reviewer.py` (13 new offline tests) and extended `tests/test_claude_plugin.py` (1 new test) → **178 total tests**.

## Verification (exact commits)

| Runtime | Target | Full suite | Fixture validator | Notes |
| --- | --- | --- | --- | --- |
| Linux / Python 3.12.16 (Git 2.56.1) | `feat/phase1-ai-review-core` (Phase 1 commit) | 178 run, 178 passed, 0 skipped, 0 failed | 10 pinned fixture metadata records passed | Full suite; `-W error::ResourceWarning`; offline fake transports only (no live LLM calls) |
| Linux / Python 3.12.16 (Git 2.56.1) | `main` (`7871ce2`) | 164 run, 164 passed, 0 skipped, 0 failed | 10 pinned fixture metadata records passed | Hosted CI run `#52520947546` green |
| Windows / Python 3.11/3.12/3.14 | `3d26a08` | 152 run, 151 passed, 1 skipped, 0 failed | 10 pinned fixture metadata records passed | Historical prior-head matrix; symlink skip on Windows |

- Release preflight (`python3 tools/release_preflight.py`) remains intentionally BLOCKED (`exit 3`: `0.1.0.dev0`, no license selected).
- **Live BYOK LLM calls** (`ai-review` against real Anthropic/OpenAI/Ollama APIs): **NOT RUN** (offline tests only).
- **Native Claude Code CLI** (`claude plugin validate`, `claude --plugin-dir`, `/ai-code-reviewer:review`): **NOT RUN** (`claude` CLI absent on this VM).
- Windows matrix / wheel build have not yet been re-run on `feat/phase1-ai-review-core`.
- No Phase 2 external linter wrappers (`ruff`, `semgrep`, `gitleaks`, etc.), Phase 3 GitHub PR commenting Action, or Phase 4 CodeRabbit/Codex benchmark scores yet.

## Next safe work

1. Test `integrations/claude/plugin/` in a real Claude Code CLI session (`claude plugin validate ./integrations/claude/plugin`, `claude --plugin-dir ./integrations/claude/plugin`, and `/ai-code-reviewer:review` on a disposable repo).
2. With owner-approved API key/budget on a non-sensitive repo, test `ai-code-reviewer ai-review --plan` then live `ai-review --confirm-upload` and compare Finder-only vs. Finder+Verifier precision/noise.
3. Build Phase 2 (opt-in read-only wrappers for installed linters: `ruff`, `mypy`, `semgrep`, `gitleaks`, `eslint`/`tsc`, `go vet`) and/or Phase 3 (GitHub Action posting 1 sticky PR summary + deduplicated inline comments).
4. Run the 10 pinned ReviewBench cases + clean controls against CodeRabbit/Codex to measure real detection & false-positive rates.
5. Owner reviews and merges the draft Phase 1 PR when ready; owner selects license/version before any public release or tag.

## Session-close rule

Before switching agents, update docs/HANDOFF_STATE.json, docs/HANDOFF.md, docs/VERIFICATION.md and append to docs/SESSION_LOG.md. Record exact commit, branch, PR, test runtime/command/result, skips, hosted CI state, untested items and next action. Do not commit secrets, raw private logs, private model output or customer source. See CHECKPOINT_PROTOCOL.md.
