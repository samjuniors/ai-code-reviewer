# Cross-agent development handoff — AI Code Reviewer

**Checkpoint:** 2026-12-31 (UTC / Asia/Kolkata). **Repository:** samjuniors/-ai-code-reviewer (private; remote redirects to `samjuniors/ai-code-reviewer`). **Stage:** active pre-release development; **NOT production-ready**. Git commits and live PR metadata remain authoritative.

## Read first

1. AGENTS.md and CLAUDE.md.
2. docs/HANDOFF_STATE.json and docs/CHECKPOINT_PROTOCOL.md.
3. docs/VERIFICATION.md, docs/DECISIONS.md, docs/ROADMAP.md, docs/RELEASE_CHECKLIST.md, docs/PRIVACY.md and SECURITY.md.
4. AGENT_REVIEW_EVIDENCE.md, REPAIR_AND_CI.md, ACTIONS_RUNNER_RECOVERY.md, ORBIT_HANDOFF.md and integrations/README.md.

## Live branch and PR state (checked 2026-12-31)

- **`main`**: `7c1634d` (PRs `#14`–`#20` all **MERGED**; **0 stale branches**; **6/6 cross-platform CI** run `#52923545312` **success** across Linux `3.11`–`3.14`, Windows `3.12`, macOS `3.12` on Node 24-pinned actions with zero deprecation warnings).
- **Live QA completed (2026-12-31):**
  - Windows clean-venv sdist/wheel build & CLI/MCP 8-tool smoke (`83b709b`).
  - Live `ruff 0.17.8`, `mypy 2.5.0`, `bandit 1.9.4` on vulnerable fixture (`5/5` `in_diff: true`) & clean controls (`C02`–`C05` `0`; `C01` `4` noisy lint/low hits).
  - Live `pr-publish --publish` on private disposable `samjuniors/ai-code-reviewer-pr-smoke#1`: sticky summary `CREATED` → `UPDATED` (`8247638581`), inline dedup verified (`2` posted → `2` skipped), `COMMENT`-only review (`6571588938`), coexists cleanly with CodeRabbit/Codex bots.
  - Live two-stage `ai-review` (`gemini-3.5-flash-lite` via `openai-compat`): PR `#1` caught `app.py:8` `shell=True` HIGH (skipped dead `verify = False`) and updated PR `#1`; `C01`–`C05` scored `0/5` false alarms (`C04` Verifier dropped `1` Finder FP).
  - Live `V01`–`V10` ReviewBench (`gemini-3.5-flash-lite` + static): pre-chunking baseline hit `diff_exceeds_budget` on `5/10` and kept `0` findings. After implementing chunked per-file diff review (`build_review_chunks` / `run_chunked_ai_review`, full-diff secret scanning before chunking) and balancing `VERIFIER_SYSTEM`: **`0` `diff_exceeds_budget` blocks** (`9/10` reviewed, `V10` credential PR blocked by `detected_sensitive_material` in `0.4s`), **`6` grounded AI findings kept** (`V07`: 2 low, `V08`: 1 medium, `V09`: 2 high + 1 medium; the `emptyWorkspaceData` one was later found to be false), and **`C01`–`C05` stayed `0/5` false alarms**.
- **Merged PR `#21` (`fix/live-qa-polish`, `3698a30`):** UTF-8 BOM support in `_read_review_file()`, unescaped status tokens inside inline-comment backticks, chunked per-file diff review (`--max-chunks`, default `8`), balanced precision/recall `VERIFIER_SYSTEM`, and updated live QA evidence.
- Repository remains **private, unlicensed (`0.1.0.dev0`), NOT production-ready** (owner confirmed keep private/unlicensed/`0.1.0.dev0` until live benchmarks & gaps are resolved).

## Product state and boundaries

- Python 3.11+ local-first standalone reviewer on `main` with deterministic Git/static checks, staged/unstaged tracked-worktree review, explicit task-scope policy, optional Ollama CLI experiment, host-authored finding grounding, repair/CI guidance, opt-in hook/PR examples, eight read-only MCP tools, a **two-stage BYOK AI review core (`ai-review`)**, **opt-in wrappers for already-installed external static analyzers (`analyze` / `ai-review --analyzers`)**, a **GitHub PR publisher (`pr-publish`, dry-run by default)**, and a draft **Claude Code plugin bundle** (`integrations/claude/plugin/`) with isolated `finder`/`verifier` subagents and `/ai-code-reviewer:review`.
- The MCP server itself remains strictly read-only: it does not invoke an LLM, run external analyzers, post PR comments, edit source, execute project tests, write Orbit state, approve a review, or authorize a merge.
- External BYOK calls via `ai-code-reviewer ai-review` (`anthropic`, `openai-compat`, `ollama`) require explicit `--confirm-upload` (or `--confirm-share-with-local-model` for local Ollama/loopback), deny HTTP redirects, block detected secrets before sending, and are tested **offline with fake transports only** (zero live API calls run).
- External analyzers (`ruff`, `mypy`, `bandit`, `semgrep`, `gitleaks`, `eslint`, `tsc`, `go_vet`) are **strictly opt-in** (default off), never install tools, run with `shell=False` + timeouts + bounded output files, tag `in_diff` against canonical added lines, redact `gitleaks` matches, disable `semgrep` network downloads/metrics (local `--semgrep-config` required), and gate repo-config analyzers (`mypy`, `eslint`, `tsc`, `go_vet`) behind `--allow-repo-tools`.
- GitHub PR publishing (`pr-publish`) is **dry-run by default** (requires `--publish` and `GITHUB_TOKEN`), maintains **one sticky summary comment** (`<!-- ai-code-reviewer:summary:v1 -->`), deduplicates inline comments via fingerprinted markers (`<!-- ai-code-reviewer:fp:<hex16> -->`), only ever submits `event: "COMMENT"`, denies redirects, and scrubs sensitive/secret fields. The example workflow `integrations/github/pr-ai-review.yml.example` is **not** installed in `.github/workflows/` and blocks fork PRs.
- All AI and analyzer findings remain evidence/hypotheses. Exact SHA/diff/path/line grounding does not establish semantic correctness or a verified fix without tests.
- Orbit is optional. No production Orbit ledger or task state is mutated by the reviewer.
- First scored benchmark (Codex, Claude Sonnet/Opus and two Gemini models): see `docs/EVALUATION.md`. Small, not blinded; supports no superiority claim. CodeRabbit is still unscored.

## Latest merged changes (on `main` @ `08dbf5d`)

- **PR `#14` (`30ed2b3`, Phase 1):** `reviewer/context_builder.py`, `reviewer/providers.py`, `reviewer/ai_reviewer.py`, `ai-review` CLI, upgraded `integrations/claude/plugin/` (`agents/finder.md`, `agents/verifier.md`, `skills/review/SKILL.md`), `tests/test_ai_reviewer.py`.
- **PR `#15` (`e566f2e`, Phase 2):** `reviewer/analyzers.py` (8 opt-in external analyzers), `read_diff_identity()` and analyzer context fields, `analyze` CLI + `--analyzers` flags, `tests/test_analyzers.py`.
- **PR `#16` (`08dbf5d`, Phase 3):** `reviewer/github_pr.py` (sticky PR summary + fingerprinted inline deduplication), `pr-publish` CLI (dry-run default), `integrations/github/pr-ai-review.yml.example`, `tests/test_github_pr.py`.

## Verification (exact commits)

| Runtime | Target | Full suite | Fixture validator | Notes |
| --- | --- | --- | --- | --- |
| Windows / Python 3.13.17 (Git 2.56.1) | `feat/phase4-reviewbench-harness` (PR `#18`, loopback proxy + finite-cost fixes) | 207 run, 203 passed, 4 skipped, 0 failed (`122.941s`) | 10 cases + 5 clean controls OK | `-W error::ResourceWarning`; skips: 2 symlink + 2 POSIX non-UTF-8; `benchmark-controls` `0` false alarms |
| Windows / Python 3.11.15, 3.12.10, 3.14.5 + Linux CI | `feat/phase4-reviewbench-harness` (`cc2abad`, PR `#18`) | Linux CI green (`3/3`, run `#52745509907`); Windows 206 run, 202 passed, 4 skipped, 0 failed per runtime | 10 cases + 5 clean controls OK on all 3 | `-W error::ResourceWarning`; skips: 2 symlink + 2 POSIX non-UTF-8 (`59.101s`, `58.460s`, `92.402s`); `benchmark-controls` `0` false alarms |
| Linux / Python 3.11, 3.12, 3.14 + Windows 3.11/3.12/3.14 | `fix/py314-compat-and-docs-sync` (`6593491`, PR `#17`) | Linux CI green (`3/3`); Windows `197` run (`193` passed, `4` skipped) | 10 pinned fixture metadata records passed | Hosted CI run `#52744811156` **success** across `3.11`, `3.12`, `3.14` |
| Windows / Python 3.14.5 | `main` (`319984c`) | 197 run, 191 passed, 4 skipped, 2 failed | 10 passed | Exposed 2 deep-JSON test assumptions fixed in `fix/py314-compat-and-docs-sync` |
| Linux / Python 3.12.16 (Git 2.56.1) | `main` (`08dbf5d`, PRs `#14`–`#16` merged) | 197 run, 197 passed, 0 skipped, 0 failed | 10 pinned fixture metadata records passed | Full suite (`11.543s`, `-W error::ResourceWarning`); hosted CI run `#52577328210` **success**; `319984c` CI `#52577588219` **success** |
| Linux / Python 3.12.16 (Git 2.56.1) | `main` (`e566f2e`, PR `#15` merged) | Hosted CI only | Passed | Hosted CI run `#52577306236` **success** |
| Linux / Python 3.12.16 (Git 2.56.1) | `main` (`30ed2b3`, PR `#14` merged) | Hosted CI only | Passed | Hosted CI run `#52577283082` **success** |
| Linux / Python 3.12.16 (Git 2.56.1) | `main` (`7871ce2`, prior consolidation) | 164 run, 164 passed, 0 skipped, 0 failed | 10 pinned fixture metadata records passed | Hosted CI run `#52520947546` green |
| Windows / Python 3.11/3.12/3.14 | `3d26a08` | 152 run, 151 passed, 1 skipped, 0 failed | 10 pinned fixture metadata records passed | Historical prior-head matrix; symlink skip on Windows |

- Release preflight (`python tools/release_preflight.py`) remains intentionally BLOCKED (`exit 3`: `0.1.0.dev0`, no license selected).
- `claude plugin validate ./integrations/claude/plugin --strict --json` (`2.1.357` / `2.1.358`): `success: true`, `errors: []`, `warnings: []` (directory checks note missing `LICENSE` and `icon`).
- **Claude Code `/ai-code-reviewer:review`:** **PASS** with Sonnet 5.6 and Opus 5.6 (2027-01-02, `-p` mode).
- **Live GitHub PR comment publishing** (`pr-publish --publish`): **PASS** on private disposable `samjuniors/ai-code-reviewer-pr-smoke#1` (`pr-ai-review.yml.example` remains uninstalled/not run).
- **Live BYOK LLM calls** (`ai-review`): **Gemini PASS** (`gemini-3.5-flash-lite`, `gemini-4-helium`); OpenAI/Anthropic provider-limit changes remain offline-tested only.
- **Windows wheel/sdist build:** **PASS** in isolated clean venv (`83b709b`); `MANIFEST.in` updated on `chore/release-housekeeping-0.1.0` to include Claude plugin JSON files and `CHANGELOG.md`.
- All 8 external analyzers have now run live on Windows (`semgrep 1.190.0`, `gitleaks 8.30.1`, `eslint`, `tsc`, Go `1.27.5` added 2026-12-31).

## Next safe work

1. Benchmark GPT and Gemini Pro (needs API key/billing) and CodeRabbit (needs a paid plan); finish Claude and `gemini-4-helium` on `V05`–`V10`; have a human confirm the finding matches.
2. Support grounding for diffs over 60,000 characters; verify native Antigravity MCP.
3. Consider optional higher `--max-chunks` / file-prioritization (skipping docs/templates when budget is tight) and reducing `bandit` low-noise alerts on `C01`.
4. Owner selects license and stable version (`0.1.0`+) only after accuracy & security gates pass; optionally delete `samjuniors/ai-code-reviewer-pr-smoke`.

## Session-close rule

Before switching agents, update docs/HANDOFF_STATE.json, docs/HANDOFF.md, docs/VERIFICATION.md and append to docs/SESSION_LOG.md. Record exact commit, branch, PR, test runtime/command/result, skips, hosted CI state, untested items and next action. Do not commit secrets, raw private logs, private model output or customer source. See CHECKPOINT_PROTOCOL.md.
