# Cross-agent development handoff — AI Code Reviewer

**Checkpoint:** 2026-12-29 (UTC / Asia/Kolkata). **Repository:** samjuniors/-ai-code-reviewer (private; remote redirects to `samjuniors/ai-code-reviewer`). **Stage:** active pre-release development; **NOT production-ready**. Git commits and live PR metadata remain authoritative.

## Read first

1. AGENTS.md and CLAUDE.md.
2. docs/HANDOFF_STATE.json and docs/CHECKPOINT_PROTOCOL.md.
3. docs/VERIFICATION.md, docs/DECISIONS.md, docs/ROADMAP.md, docs/RELEASE_CHECKLIST.md, docs/PRIVACY.md and SECURITY.md.
4. AGENT_REVIEW_EVIDENCE.md, REPAIR_AND_CI.md, ACTIONS_RUNNER_RECOVERY.md, ORBIT_HANDOFF.md and integrations/README.md.

## Live branch and PR state (checked 2026-12-29)

- `main`: `d3da75753814d59a32b0b6bf7b1ef6234a298b1e` (previous stack consolidated at `7871ce2`, CI run `#52520947546` green; `d3da757` CI run `#52521290001` green).
- Open draft PR **`#14`** (`feat/phase1-ai-review-core` @ `c60eab9`, CI run `#52529254977` **success**): Phase 1 two-stage AI review core + upgraded Claude Code plugin `/ai-code-reviewer:review`.
- Open draft PR **`#15`** (`feat/phase2-static-analyzers` @ `19dba26`, CI run `#52550863511` **success**): Phase 2 opt-in external static analyzer wrappers + standalone `analyze` CLI.
- Active draft feature branch: **`feat/phase3-github-pr-publisher`** (branched from `feat/phase2-static-analyzers` `19dba26`; adds sticky PR summary + deduplicated inline PR comments publisher, `pr-publish` CLI, and opt-in `pr-ai-review.yml.example`).
- Repository remains private, unlicensed (`0.1.0.dev0`), and NOT production-ready. No public visibility change, tag, license selection, paid model call, or external source upload is authorized.

## Product state and boundaries

- Python 3.11+ local-first standalone reviewer with deterministic Git/static checks, staged/unstaged tracked-worktree review, explicit task-scope policy, optional Ollama CLI experiment, host-authored finding grounding, repair/CI guidance, opt-in hook/PR examples, eight read-only MCP tools, a **two-stage BYOK AI review core (`ai-review`)**, **opt-in wrappers for already-installed external static analyzers (`analyze` / `ai-review --analyzers`)**, a **GitHub PR publisher (`pr-publish`, dry-run by default)**, and a draft **Claude Code plugin bundle** (`integrations/claude/plugin/`) with isolated `finder`/`verifier` subagents and `/ai-code-reviewer:review`.
- The MCP server itself remains strictly read-only: it does not invoke an LLM, run external analyzers, post PR comments, edit source, execute project tests, write Orbit state, approve a review, or authorize a merge.
- External BYOK calls via `ai-code-reviewer ai-review` (`anthropic`, `openai-compat`, `ollama`) require explicit `--confirm-upload` (or `--confirm-share-with-local-model` for local Ollama/loopback), deny HTTP redirects, block detected secrets before sending, and are tested **offline with fake transports only** (zero live API calls run).
- External analyzers (`ruff`, `mypy`, `bandit`, `semgrep`, `gitleaks`, `eslint`, `tsc`, `go_vet`) are **strictly opt-in** (default off), never install tools, run with `shell=False` + timeouts + bounded output files, tag `in_diff` against canonical added lines, redact `gitleaks` matches, disable `semgrep` network downloads/metrics (local `--semgrep-config` required), and gate repo-config analyzers (`mypy`, `eslint`, `tsc`, `go_vet`) behind `--allow-repo-tools`.
- GitHub PR publishing (`pr-publish`) is **dry-run by default** (requires `--publish` and `GITHUB_TOKEN`), maintains **one sticky summary comment** (`<!-- ai-code-reviewer:summary:v1 -->`), deduplicates inline comments via fingerprinted markers (`<!-- ai-code-reviewer:fp:<hex16> -->`), only ever submits `event: "COMMENT"`, denies redirects, and scrubs sensitive/secret fields. The example workflow `integrations/github/pr-ai-review.yml.example` is **not** installed in `.github/workflows/` and blocks fork PRs.
- All AI and analyzer findings remain evidence/hypotheses. Exact SHA/diff/path/line grounding does not establish semantic correctness or a verified fix without tests.
- Orbit is optional. No production Orbit ledger or task state is mutated by the reviewer.
- No measured Phase 4 CodeRabbit/Codex benchmark score exists yet.

## Latest code changes (on `feat/phase3-github-pr-publisher`)

- `reviewer/github_pr.py`: stdlib-only sticky PR summary & deduplicated inline comment publisher (`GitHubPRClient`, `publish_pr_review`, `render_sticky_summary`, `render_inline_comment_body`, `compute_fingerprint`), normalizing `ai-review`, `analyze`, and static `review` reports; rejects traversal paths, non-diff analyzer lines, and redirects; never submits `APPROVE`/`REQUEST_CHANGES`.
- `reviewer/cli.py`: added `pr-publish` subcommand (dry-run by default; requires `--publish` for network calls), allowed `max_bytes=256_000` in `_read_review_file()`, and caught `GitHubPublishError`.
- `integrations/github/pr-ai-review.yml.example`: SHA-pinned, fork-safe `pull_request` (never `pull_request_target`) workflow example executing strictly from trusted base checkout; NOT enabled automatically.
- `integrations/README.md`: added pointer to `pr-ai-review.yml.example` and `pr-publish`.
- `tests/test_github_pr.py` (6 new offline tests incl. disposable loopback HTTP server) + extended `tests/test_push_pr_integrations.py` (1 new test + SHA-pin coverage) → **197 total tests**.

## Verification (exact commits)

| Runtime | Target | Full suite | Fixture validator | Notes |
| --- | --- | --- | --- | --- |
| Linux / Python 3.12.16 (Git 2.56.1) | `feat/phase3-github-pr-publisher` (Phase 3 commit) | 197 run, 197 passed, 0 skipped, 0 failed | 10 pinned fixture metadata records passed | Full suite (`14.286s`, `-W error::ResourceWarning`); offline + loopback HTTP server; no live GitHub PR comments posted |
| Linux / Python 3.12.16 (Git 2.56.1) | `feat/phase2-static-analyzers` (`19dba26`, PR `#15`) | 190 run, 190 passed, 0 skipped, 0 failed | 10 pinned fixture metadata records passed | Hosted CI run `#52550863511` **success**; real `ruff 0.17.5` & `mypy 2.4.1` smoke passed |
| Linux / Python 3.12.16 (Git 2.56.1) | `feat/phase1-ai-review-core` (`c60eab9`, PR `#14`) | 178 run, 178 passed, 0 skipped, 0 failed | 10 pinned fixture metadata records passed | Hosted CI run `#52529254977` **success**; offline fake transports only |
| Linux / Python 3.12.16 (Git 2.56.1) | `main` (`7871ce2`) | 164 run, 164 passed, 0 skipped, 0 failed | 10 pinned fixture metadata records passed | Hosted CI run `#52520947546` green |
| Windows / Python 3.11/3.12/3.14 | `3d26a08` | 152 run, 151 passed, 1 skipped, 0 failed | 10 pinned fixture metadata records passed | Historical prior-head matrix; symlink skip on Windows |

- Release preflight (`python3 tools/release_preflight.py`) remains intentionally BLOCKED (`exit 3`: `0.1.0.dev0`, no license selected).
- **Live GitHub PR comment publishing** (`pr-publish --publish` / `pr-ai-review.yml.example` on a disposable repo): **NOT RUN**.
- **Live BYOK LLM calls** (`ai-review` against real Anthropic/OpenAI/Ollama APIs): **NOT RUN** (offline tests only).
- **Native Claude Code CLI** (`claude plugin validate`, `claude --plugin-dir`, `/ai-code-reviewer:review`): **NOT RUN** (`claude` CLI absent on this VM).
- Live `bandit`, `semgrep`, `gitleaks`, `tsc` binaries absent in VM (tested via fake runners).
- Windows matrix / wheel build have not yet been re-run on Phases 1–3.
- No Phase 4 ReviewBench CodeRabbit/Codex benchmark scores yet.

## Next safe work

1. Test `integrations/claude/plugin/` in a real Claude Code CLI session (`claude plugin validate ./integrations/claude/plugin`, `claude --plugin-dir ./integrations/claude/plugin`, and `/ai-code-reviewer:review` on a disposable repo).
2. With owner-approved API key/budget on a non-sensitive repo, test `ai-code-reviewer ai-review --plan` then live `ai-review --confirm-upload` (with and without `--analyzers auto`) and `pr-publish --publish` on a disposable PR (Issues `#3` / `#6` / `#8`).
3. Run Phase 4: the 10 pinned ReviewBench cases + clean controls against CodeRabbit/Codex to measure real detection & false-positive rates.
4. Owner reviews and merges draft PRs `#14`, `#15`, and the draft Phase 3 PR when ready; owner selects license/version before any public release or tag.

## Session-close rule

Before switching agents, update docs/HANDOFF_STATE.json, docs/HANDOFF.md, docs/VERIFICATION.md and append to docs/SESSION_LOG.md. Record exact commit, branch, PR, test runtime/command/result, skips, hosted CI state, untested items and next action. Do not commit secrets, raw private logs, private model output or customer source. See CHECKPOINT_PROTOCOL.md.
