# Cross-agent development handoff — AI Code Reviewer

**Checkpoint:** 2026-12-31 (UTC / Asia/Kolkata). **Repository:** samjuniors/-ai-code-reviewer (private; remote redirects to `samjuniors/ai-code-reviewer`). **Stage:** active pre-release development; **NOT production-ready**. Git commits and live PR metadata remain authoritative.

## Read first

1. AGENTS.md and CLAUDE.md.
2. docs/HANDOFF_STATE.json and docs/CHECKPOINT_PROTOCOL.md.
3. docs/VERIFICATION.md, docs/DECISIONS.md, docs/ROADMAP.md, docs/RELEASE_CHECKLIST.md, docs/PRIVACY.md and SECURITY.md.
4. AGENT_REVIEW_EVIDENCE.md, REPAIR_AND_CI.md, ACTIONS_RUNNER_RECOVERY.md, ORBIT_HANDOFF.md and integrations/README.md.

## Live branch and PR state (checked 2026-12-31)

- **`main`**: `319984c32d7f884d77f9fc5e248e8f4b7e852880` (PRs `#14`, `#15`, and `#16` all **MERGED** into `main`; hosted CI run `#52577588219` **success**; Linux `197/197` tests passed in `11.543s`).
- **Open draft PR `#17` (`fix/py314-compat-and-docs-sync` @ `6593491`, targeting `main`):** fixes Python 3.14 deep-JSON test assumptions (`test_experiment.py`, `test_ollama.py`, `test_agent_review.py`), expands `.github/workflows/validate.yml` to `["3.11", "3.12", "3.14"]` (hosted CI run `#52744811156` **success** on all 3), syncs `README.md` and `CLAUDE.md`, and records Windows 3-runtime verification + `claude plugin validate --strict` (`2.1.357`).
- **Open draft PR `#18` (`feat/phase4-reviewbench-harness`, stacked on PR `#17` `6593491`; prior head `cc2abad` passed CI run `#52745509907` on 3.11/3.12/3.14):** adds synthetic clean-change negative controls (`benchmarks/controls.json`), `reviewer/benchmark.py` (schema validation, `NOT_RUN` skeleton generator, disposable Git control runner, blind precision/recall/F1/high-severity-miss/cost scorer), CLI commands `benchmark-init`/`benchmark-controls`/`benchmark-score`, and `tests/test_benchmark.py`. Follow-up fixes on this branch (2026-12-31): `reviewer/github_pr.py` now bypasses env proxies on loopback hosts and normalizes 3xx `HTTPError` to `GITHUB_REDIRECT_DENIED` (matching `providers.py`/`ollama.py`), and `reviewer/benchmark.py` rejects non-finite (`NaN`/`Inf`) `cost_usd`.
- The 3 merged phase branches remain on GitHub pending owner cleanup approval.
- Repository remains private, unlicensed (`0.1.0.dev0`), and NOT production-ready. No public visibility change, tag, license selection, paid model call, or external source upload is authorized.

## Product state and boundaries

- Python 3.11+ local-first standalone reviewer on `main` with deterministic Git/static checks, staged/unstaged tracked-worktree review, explicit task-scope policy, optional Ollama CLI experiment, host-authored finding grounding, repair/CI guidance, opt-in hook/PR examples, eight read-only MCP tools, a **two-stage BYOK AI review core (`ai-review`)**, **opt-in wrappers for already-installed external static analyzers (`analyze` / `ai-review --analyzers`)**, a **GitHub PR publisher (`pr-publish`, dry-run by default)**, and a draft **Claude Code plugin bundle** (`integrations/claude/plugin/`) with isolated `finder`/`verifier` subagents and `/ai-code-reviewer:review`.
- The MCP server itself remains strictly read-only: it does not invoke an LLM, run external analyzers, post PR comments, edit source, execute project tests, write Orbit state, approve a review, or authorize a merge.
- External BYOK calls via `ai-code-reviewer ai-review` (`anthropic`, `openai-compat`, `ollama`) require explicit `--confirm-upload` (or `--confirm-share-with-local-model` for local Ollama/loopback), deny HTTP redirects, block detected secrets before sending, and are tested **offline with fake transports only** (zero live API calls run).
- External analyzers (`ruff`, `mypy`, `bandit`, `semgrep`, `gitleaks`, `eslint`, `tsc`, `go_vet`) are **strictly opt-in** (default off), never install tools, run with `shell=False` + timeouts + bounded output files, tag `in_diff` against canonical added lines, redact `gitleaks` matches, disable `semgrep` network downloads/metrics (local `--semgrep-config` required), and gate repo-config analyzers (`mypy`, `eslint`, `tsc`, `go_vet`) behind `--allow-repo-tools`.
- GitHub PR publishing (`pr-publish`) is **dry-run by default** (requires `--publish` and `GITHUB_TOKEN`), maintains **one sticky summary comment** (`<!-- ai-code-reviewer:summary:v1 -->`), deduplicates inline comments via fingerprinted markers (`<!-- ai-code-reviewer:fp:<hex16> -->`), only ever submits `event: "COMMENT"`, denies redirects, and scrubs sensitive/secret fields. The example workflow `integrations/github/pr-ai-review.yml.example` is **not** installed in `.github/workflows/` and blocks fork PRs.
- All AI and analyzer findings remain evidence/hypotheses. Exact SHA/diff/path/line grounding does not establish semantic correctness or a verified fix without tests.
- Orbit is optional. No production Orbit ledger or task state is mutated by the reviewer.
- No measured Phase 4 CodeRabbit/Codex benchmark score exists yet.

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
- `claude plugin validate ./integrations/claude/plugin --strict --json` (`2.1.357 (Claude Code)`): `success: true`, `errors: []`, `warnings: []` (directory checks note missing `LICENSE` and `icon`).
- **Interactive Claude Code `/ai-code-reviewer:review` session:** **NOT RUN** (requires live Claude model/API session consent).
- **Live GitHub PR comment publishing** (`pr-publish --publish` / `pr-ai-review.yml.example` on a disposable repo): **NOT RUN**.
- **Live BYOK LLM calls** (`ai-review` against real Anthropic/OpenAI/Ollama APIs): **NOT RUN** (offline tests only).
- **Windows wheel/sdist build** on `main`: **NOT RUN** (`setuptools`, `build`, and `wheel` are not installed in the local Windows Python environments).
- Live `bandit`, `semgrep`, `gitleaks`, `tsc` binaries absent in VM (tested via fake runners).
- No Phase 4 ReviewBench CodeRabbit/Codex benchmark scores yet.

## Next safe work

1. Review and (when owner authorizes) merge draft PR `#17` (`fix/py314-compat-and-docs-sync`), then retarget and merge draft PR `#18` (`feat/phase4-reviewbench-harness`) to `main`.
2. With explicit owner API/write consent on a disposable repo, run interactive `/ai-code-reviewer:review`, live `ai-review --confirm-upload` (with/without `--analyzers auto`), and `pr-publish --publish` (Issues `#3` / `#6` / `#8`), plus live ReviewBench runs against CodeRabbit/Codex using `benchmark-score`.
3. Install `setuptools`/`build` in an approved isolated venv to re-verify sdist/wheel packaging on Windows.
4. Owner selects license and stable version (e.g. `0.1.0` or `0.1.0a1`) before any tag, release, or public visibility change; optionally delete the 3 merged phase branches.

## Session-close rule

Before switching agents, update docs/HANDOFF_STATE.json, docs/HANDOFF.md, docs/VERIFICATION.md and append to docs/SESSION_LOG.md. Record exact commit, branch, PR, test runtime/command/result, skips, hosted CI state, untested items and next action. Do not commit secrets, raw private logs, private model output or customer source. See CHECKPOINT_PROTOCOL.md.
