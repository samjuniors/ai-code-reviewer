# Cross-agent session log (append-only)

Append a short, factual checkpoint for every development/handoff session. Do not erase older results; correct them with a new dated note and source. For per-session required fields see [CHECKPOINT_PROTOCOL.md](CHECKPOINT_PROTOCOL.md).

## 2026-11-21 — ChatGPT handoff foundation

- Repository: `samjuniors/-ai-code-reviewer`; private. Base feature branch `feat/reviewer-agent-evidence`, head `be720885b327eea92145571d7f012a3a92b98152`; source code-tested ancestor `f5afe2e0e2423c5638db8f9eaf8831522a7d231b`.
- Created docs-only branch `docs/portable-agent-handoff-20261121` for independent ChatGPT ↔ Claude Code ↔ Codex/Antigravity continuity; added root agent instructions, dated checkpoint, decisions, verification and protocol docs. Do not infer any runtime feature completion from documentation.
- Live PR scan: draft PRs #2/#4/#5/#7/#9/#10/#11/#12; PR #10 latest head `900e64aca67e645b6322fd8e8d046245a1c50f59` diverges from PR #12. No merge, release, license, visibility or owner-billing changes.
- GitHub Actions previously blocked before runner assignment by account payments/spending limit (issue #1). Native Claude remains unverified after an unsuccessful API retry attempt. Owner decisions remain pending.
- **Tests executed in this session:** NONE (GitHub docs-only change). Previous Python/Codex/packaging results are **historical** and recorded in [VERIFICATION.md](VERIFICATION.md).
- **Next:** inspect and safely reconcile PR #10 extra commit against top stack, then run full local regression and preserve exact evidence. Do not blindly rebase or force push; keep PRs draft and repo private.

## 2026-11-25 — parser integration, Ollama cleanup and runtime matrix

- Resumed from PR #12 and created an isolated Windows checkout at the exact saved SHA. No pre-existing user worktree was overwritten.
- Audited PR #10/#11/#12. PR #10's unique Unicode source-line delimiter fix (900e64a) was cherry-picked into PR #12 as f80782d; the PR #12 feature branch now contains that fix. No PR was merged to main.
- Found Python 3.14 emitted an implicit HTTPError cleanup ResourceWarning in the Ollama redirect error path. Updated reviewer/ollama.py to close HTTPError response bodies and extended the regression test to assert closure. Redirects remain denied.
- Pushed code commits to PR #12: f80782d04d2dac9dbdf9389dbbcfdc236acfefd3 and 70b25f3f9c19e4473364db182fc816efe3b69b7f.
- Full Windows suites at 70b25f3: Python 3.11.15 — 147 run / 146 pass / 1 skip / 0 fail; Python 3.12.10 — 147 / 146 / 1 / 0; Python 3.14.5 — 147 / 146 / 1 / 0, with -W error::ResourceWarning. Ten pinned fixture metadata records validated on all three runtimes. The skip is the Windows symlink privilege limitation.
- tools/release_preflight.py returned exit 3 / BLOCKED because the development version is not publishable and no license has been selected. This is expected; no release action was taken.
- Latest hosted run #45553375817 for 70b25f3 failed before runner assignment (runner_id=0, zero steps). Earlier run #44273955874 explicitly reported failed payment OR insufficient spending cap. Owner billing inspection remains required.
- Native Claude and Antigravity acceptance, real-model accuracy, hosted CI, Linux/macOS, licensing and release remain open. No source upload, paid model call, billing change, merge or release was made.
- Next: owner resolves the Actions billing/spending restriction and reruns CI; meanwhile continue isolated cross-host QA and product-quality review. Keep PRs draft and repository private.

## 2026-11-25 — bounded Git output streaming

- Continued the security review of the Git diff pipeline and found that its byte cap was checked only after Git had written all stdout to a temporary file. This could allow a very large diff to consume disk space before rejection.
- Replaced unbounded subprocess.run-to-temp output with a streaming Popen reader. The reader checks each chunk before writing, terminates Git when the next chunk would exceed max_bytes, preserves stderr suppression, and keeps the 40-second process timeout.
- Added a regression test proving that an oversized producer is killed and the temporary file never exceeds the configured cap; updated the stderr-suppression test for the streaming process.
- Pushed commit 11227c9d79e8a15b0c407701724f37dba5a7640c to PR #12.
- Full Windows suites at 11227c9: Python 3.11.15 — 148 run / 147 pass / 1 skip / 0 fail; Python 3.12.10 — 148 / 147 / 1 / 0; Python 3.14.5 — 148 / 147 / 1 / 0 with -W error::ResourceWarning. Ten pinned fixture metadata records validated on each runtime. The skip remains the Windows symlink privilege limitation.
- Latest hosted run #45554562822 failed before runner assignment (runner_id=0, zero steps). The earlier #44273955874 billing/spending annotation remains the only explicit cause evidence; owner inspection is still required.
- No merge, release, billing change, external source upload or paid model call was made.

## 2026-11-25 — deterministic Ollama redirect tests

- Exact-head verification exposed an intermittent Windows loopback 302 test failure. A trace showed a connection-aborted socket error before the redirect handler was invoked; the security behavior itself was not disproved.
- Replaced the race-prone loopback 302 integration test with deterministic checks of the _NoRedirect handler and the proxyless opener configuration. Kept the separate loopback HTTP 200 transport test and the HTTPError response-close regression.
- Pushed test-only commit f4de8ed0ae9148e15521d08d34b3d35809a22a25 to PR #12.
- Full Windows suites at f4de8ed: Python 3.11.15 — 149 run / 148 pass / 1 skip / 0 fail; Python 3.12.10 — 149 / 148 / 1 / 0; Python 3.14.5 — 149 / 148 / 1 / 0 with -W error::ResourceWarning. Ten pinned fixture metadata records validated on all three runtimes.
- Latest hosted run #45555633347 failed before runner assignment (runner_id=0, zero steps). Owner billing/spending inspection remains required; no test step executed.
- No merge, release, billing change, external source upload or paid model call was made.

## 2026-11-25 — provider-token static detection parity

- Audited the static review and AI-input safety paths. Found that the AI packet gate rejected selected GitHub/OpenAI token formats, but the normal static review did not report them.
- Added one shared `MORE_SECRETS` pattern in `reviewer/rules.py` and reused it from `reviewer/experiment.py`. SEC001 now flags GitHub fine-grained/legacy token shapes and OpenAI `sk-` keys on added lines, without echoing matched source text. The pattern set is intentionally limited and is not comprehensive secret scanning.
- Added regression coverage for token detection, output non-disclosure, short-placeholder controls and packet blocking.
- Pushed code commit `6191869af3a87c66e177cfba038c975cf732e052` to PR #12 (`feat/reviewer-agent-evidence`).
- Full Windows suites at 6191869: Python 3.11.15 — 150 run / 149 pass / 1 skip / 0 fail; Python 3.12.10 — 150 / 149 / 1 / 0; Python 3.14.5 — 150 / 149 / 1 / 0. All three ran with `-W error::ResourceWarning`. The skip remains the Windows symlink privilege limitation.
- Ten pinned fixture metadata records validated offline on Python 3.11.15, 3.12.10 and 3.14.5. These are metadata checks, not review-accuracy scores.
- Latest hosted Actions run #45562116366 for 6191869 again failed before runner assignment (runner_id=0, empty runner name, zero steps). No hosted test step ran; owner billing/spending inspection remains required.
- Updated the docs branch by merging the new PR #12 code head; PRs remain draft. No merge to main, release, billing change, external source upload or paid model call was made.
- Next: continue the broader static-rule and host-authored finding evidence audit; native Claude Code and Antigravity acceptance and benchmark work remain open.

## 2026-11-25 — MCP nested-JSON parse resilience

- Audited the MCP stdio request parser and found that deeply nested JSON within the 32 KB frame limit can raise `RecursionError` on Python 3.11/3.12. The serve loop previously caught only `ValueError` and `UnicodeDecodeError`, so this malformed request could terminate the MCP process.
- Added `RecursionError` to the fail-closed parse-error path. The regression sends a 20 KB nested JSON frame followed by a valid ping and verifies that the server returns a safe error/rejection for the first frame and still serves the ping.
- Python 3.14's JSON decoder accepts the same nesting depth and the JSON-RPC layer rejects its top-level array as Invalid Request; the test accepts either safe rejection while requiring the next request to succeed.
- Pushed code commit `de411eebe6b3bf62cdf5005297e001c9ab326916` to PR #12 (`feat/reviewer-agent-evidence`).
- Full Windows suites at de411ee: Python 3.11.15 — 151 run / 150 pass / 1 skip / 0 fail; Python 3.12.10 — 151 / 150 / 1 / 0; Python 3.14.5 — 151 / 150 / 1 / 0. All three ran with `-W error::ResourceWarning`. The skip remains the Windows symlink privilege limitation.
- Ten pinned fixture metadata records validated offline on Python 3.11.15, 3.12.10 and 3.14.5.
- Latest hosted Actions run #45564520196 for de411ee failed before runner assignment (runner_id=0, empty runner name, zero steps). No hosted test step ran; owner billing/spending inspection remains required.
- PR #12 and PR #13 remain draft. No merge to main, release, billing change, external source upload or paid model call was made.
- Next: continue static-rule and host-authored evidence quality audit; native Claude Code and Antigravity acceptance, Linux/macOS validation and model benchmark remain open.

## 2026-11-25 — file-based JSON recursion error handling

- Continued the input-boundary audit after MCP stdio hardening. Found the same uncaught `RecursionError` possibility in three local JSON loaders: task-policy files, CI-triage files and saved review reports.
- Added recursion-error handling to `load_policy`, `diagnose_ci_file` and the CLI review-file loader. The CLI now emits bounded error codes rather than a Python traceback for deeply nested input.
- Added a regression that exercises all three CLI paths with a 20 KB nested JSON file; it verifies exit code 2 and no traceback.
- Pushed code commit `3d26a08056890c79cdc6feb4c745cecb6071256d` to PR #12 (`feat/reviewer-agent-evidence`).
- Full Windows suites at 3d26a08: Python 3.11.15 — 152 run / 151 pass / 1 skip / 0 fail; Python 3.12.10 — 152 / 151 / 1 / 0; Python 3.14.5 — 152 / 151 / 1 / 0. All three ran with `-W error::ResourceWarning`. The skip remains the Windows symlink privilege limitation.
- Ten pinned fixture metadata records validated offline on Python 3.11.15, 3.12.10 and 3.14.5.
- No new hosted Actions run is observed for 3d26a08 at this checkpoint. The latest observed run #45564520196 is for prior commit de411ee and failed before runner assignment (runner_id=0, empty runner name, zero steps).
- PR #12 and PR #13 remain draft. No merge to main, release, billing change, external source upload or paid model call was made.
- Next: continue broader static-rule and agent-evidence quality audit; hosted CI recovery and native Claude/Antigravity acceptance remain open.

## 2026-11-25 — hosted CI recheck

- GitHub Actions run #45565669782 was observed for current code head `3d26a08056890c79cdc6feb4c745cecb6071256d`.
- Job metadata confirms `runner_id=0`, empty runner name, and zero executed steps. The workflow failed before runner assignment; it provides no hosted test result.
- The earlier conclusion that no run was observed for 3d26a08 is superseded by this run. Current status is now confirmed: a run exists, but no hosted runner started.
- Owner action remains to inspect GitHub Billing & plans, payment status and Actions spending cap, then rerun CI after the restriction is resolved. No billing settings were changed by the agent.

## 2026-12-22 — Linux verification, SEC001 recheck parity and input sanitization

- Checked out PR #12 (`feat/reviewer-agent-evidence`) at `3d26a08056890c79cdc6feb4c745cecb6071256d` on Linux (Python 3.12.16, Git 2.56.1).
- Baseline Linux run at `3d26a08`: `152` run, **`152` passed, `0` skipped** (including `test_disallow_symlink_escape`, previously skipped on Windows), `0` failed with `-W error::ResourceWarning`; 10 pinned fixture metadata records validated offline; `tools/release_preflight.py` exited `3` (`BLOCKED` on `publishable_version` and `license_selected`); `integrations/git-hooks/pre-push.example` passed `sh -n` and disposable-repo hook checks (clean push, `PY002` block, new branch missing/with explicit base).
- Audit findings fixed and committed as `fedb08ccbcc4edcc6ff56d3ac6a7c4d89b06a6f4` on PR #12:
  1. `reviewer/fix_cycle.py`: added `MORE_SECRETS` to `MATCH_RULE["SEC001"]` for parity with `reviewer/rules.py` (previously `fix-recheck` reported `NOT_DETECTED_NEEDS_TESTS` even when a flagged GitHub/OpenAI token remained in the file). Added regression test `test_provider_token_remains_still_detected_on_recheck` covering `github_pat_`, `ghp_`, and `sk-`.
  2. `reviewer/pr_checks.py`: aligned `_safe_markdown()` with `_workflow_sanitize()` to strip C1 controls (`127..159`) and Unicode line/paragraph separators (`U+2028`, `U+2029`). Extended `test_summary_suppresses_untrusted_links_images_and_terminal_controls`.
  3. `reviewer/agent_review.py`, `reviewer/ollama.py`, `reviewer/experiment.py`: caught `RecursionError` on deeply nested JSON serialization/parsing and returned bounded errors (`AgentReviewError`, `OllamaError`, `ValueError`). Added depth-`10_000` regression tests in `test_agent_review.py`, `test_ollama.py`, and `test_experiment.py`.
- Re-verification on Linux Python 3.12.16 at `fedb08c`: `python3 tools/validate_fixtures.py` passed (10 metadata records); `python3 -W error::ResourceWarning -m unittest discover -s tests` → **`156` run, `156` passed, `0` skipped, `0` failed** (`9.183s`).
- Noted minor untouched follow-ups: `integrations/git-hooks/pre-push.example` invokes `python` directly (Linux hosts without a `python` symlink need a `python3` fallback), and `reviewer/worktree.py` decodes `--name-only -z` with `"replace"` vs `reviewer/gitdiff.py`'s `"surrogateescape"`.
- Merged `fedb08c` into PR #13 (`docs/portable-agent-handoff-20261121`) via merge commit and updated handoff docs.
- GitHub Actions run `#51103692696` for `fedb08c` completed `failure` before runner assignment (job `157805309841`, `runner_id=0`, empty runner name, 0 steps); prior run `#45565669782` (`3d26a08`) failed the same way. Owner billing/spending-limit resolution remains required.
- PRs remain draft; no merge to `main`, force-push, release, license selection, billing change, external source upload or paid model call was made.
- Next: owner resolves GitHub Actions billing/spending restriction and reruns CI, re-run Windows Python 3.11/3.12/3.14 matrix on `fedb08c`, and continue Claude Code/Antigravity MCP acceptance and benchmark work.

## 2026-12-27 — non-UTF-8 POSIX path safety, pre-push `python3` fallback, MCP & hook QA

- Re-checked live GitHub state: no external commits or billing resolution since 2026-12-22 (`fedb08c` run `#51103692696` and `4e918a5` run `#51104133405` both failed before runner assignment with `runner_id=0`, `0` steps).
- Checked available tools in this Linux VM: `claude`, `codex`, `ollama`, and `setuptools` are not installed (so wheel build and native host runs were not attempted).
- Reproduced a real Linux crash on committed non-UTF-8 POSIX filenames (`b"evil_\xff.py"`): `review --format json` and `review --format markdown` crashed with exit `1` (`UnicodeEncodeError: surrogates not allowed`), and `pr-check --emit-annotations` failed with exit `2`. Also confirmed `pr-review.yml.example` shallow fetch imports candidate commit objects cleanly.
- Fixed and pushed commit `6edff2c9278eae95e8952bc39383819edbc9c079` to PR `#12` (`feat/reviewer-agent-evidence`):
  1. `reviewer/pr_checks.py`: replaced lone surrogates (`0xD800..0xDFFF`) with `U+FFFD` in `_safe_markdown()` and `_workflow_sanitize()`.
  2. `reviewer/cli.py`: added `_utf8_safe()` for `markdown()` output and switched all 6 CLI `json.dumps()` calls to `ensure_ascii=True` (RFC-safe, lossless `\udcXX` escapes, matching `mcp_server.py`).
  3. `reviewer/worktree.py`: aligned `--name-only -z` and `ls-files --others -z` decoding with `reviewer/gitdiff.py` (`surrogateescape`) so distinct invalid-UTF-8 filenames do not collide.
  4. `integrations/git-hooks/pre-push.example`: added `python` → `python3` fallback on POSIX.
  5. Added/updated regression tests in `test_pr_checks.py`, `test_push_pr_cli.py`, `test_worktree.py`, and `test_push_pr_integrations.py`.
- Verification on Linux Python 3.12.16 / Git 2.56.1 (identical tree as `6edff2c`):
  - `sh -n integrations/git-hooks/pre-push.example`: PASS.
  - `python3 tools/validate_fixtures.py`: OK (10 pinned metadata records).
  - `python3 -W error::ResourceWarning -m unittest discover -s tests`: **`159` run, `159` passed, `0` skipped, `0` failed** (`10.703s`).
  - Real `python3 -m reviewer.mcp_server` stdio smoke: `initialize`, `tools/list` (`8` tools), all `8` tools succeeded, and `..` + escaping symlink denied with `OUTSIDE_ALLOWED_ROOT`.
  - Pre-push & PR-check QA matrix with `python3`-only `PATH` (no `python`): clean push, `PY002` block, multi-ref, non-FF block, deletion/no-op skips, `--no-verify` bypass, and non-UTF-8 + `U+2028` `pr-check` summary/annotations all passed.
- **Hosted GitHub Actions is now GREEN on `6edff2c`:** run `#52114064516`, job `161143476620` (`metadata`), runner `1000046176` (`GitHub Actions 1000046176`), `2026-12-27T13:15:24Z`–`13:15:33Z`, all steps `success` (`actions/checkout@v4`, `actions/setup-python@v5`, `Validate fixture records`, `Unit tests`). Owner may review and close Issue `#1` (not auto-closed here).
- Merged `6edff2c` into PR `#13` (`docs/portable-agent-handoff-20261121`). PRs remain draft; no merge to `main`, force-push, billing/license/visibility change, or external model call was made.
- Next: confirm PR `#13` CI run and review closing Issue `#1`; re-run Windows Python 3.11/3.12/3.14 matrix + wheel build on `6edff2c`; run native Claude/Antigravity MCP acceptance; SHA-pin third-party actions in `pr-review.yml.example` before real-repo testing.

## 2026-12-27 — SHA-pin `pr-review.yml.example` and verify PR `#13` green CI

- Confirmed PR `#13` (`05c0c08`) hosted GitHub Actions run `#52114292224` also passed (`completed/success`).
- Looked up real commit SHAs via `gh api`: `actions/checkout` `v4` (`v4.4.0`) → `11d5960a326750d5838078e36cf38b85af677262`; `actions/setup-python` `v5` (`v5.6.0`) → `a26af69be951a213d495a4c3e4e4022e16d87065`.
- Updated `integrations/github/pr-review.yml.example` to pin all three `uses:` entries to those full 40-char commit SHAs with version comments, and added `test_pr_workflow_pins_actions_to_full_commit_sha` in `tests/test_push_pr_integrations.py`. Left `.github/workflows/validate.yml` untouched for minimal scope.
- Verified on Linux Python 3.12.16: `python3 tools/validate_fixtures.py` passed (`10` records); `python3 -W error::ResourceWarning -m unittest discover -s tests` → **`160` run, `160` passed, `0` skipped, `0` failed** (`8.644s`).
- Pushed `2044e356ceb73ac6884ac732b2742ade61bcf339` to PR `#12` (`feat/reviewer-agent-evidence`); hosted run `#52117395322` queued right after push. Merged `2044e35` into PR `#13`.
- Next: review closing Issue `#1`, check run `#52117395322`, re-run Windows matrix + wheel build on `2044e35`, test `pr-review.yml.example` on a disposable GitHub repo, and continue native host / benchmark QA.

## 2026-12-28 — close Issue `#1` and SHA-pin `.github/workflows/validate.yml`

- Confirmed four consecutive green hosted GitHub Actions runs (each with a real runner and 8 passing steps): `#52114064516` (`6edff2c`, runner `1000046176`), `#52114292224` (`05c0c08`, runner `1000046177`), `#52117395322` (`2044e35`, runner `1000046178`), and `#52117498604` (`7b91b06`, runner `1000046179`).
- Commented with exact evidence and closed Issue `#1` as `completed` per owner authorization.
- SHA-pinned `.github/workflows/validate.yml` to `actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4.4.0` and `actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065 # v5.6.0`, and extended `test_pr_workflow_pins_actions_to_full_commit_sha` to verify both workflows.
- Verified on Linux Python 3.12.16: `python3 tools/validate_fixtures.py` passed (`10` records); `python3 -W error::ResourceWarning -m unittest discover -s tests` → **`160` run, `160` passed, `0` skipped, `0` failed** (`8.290s`).
- Pushed `605db6fac626e291d6660748571449eeaed8e9c9` to PR `#12`; merged into PR `#13`. Hosted run `#52237411903` for `605db6f` (SHA-pinned `validate.yml`) **PASSED** (`completed/success`, job `161538821592`, runner `1000046603`, `8` steps).
- Next: choose next delivery wrapper (plugin bundle, VS Code extension, or disposable-repo PR workflow test), re-run Windows matrix + wheel build on `605db6f`, and continue native host / benchmark QA.

## 2026-12-29 — draft Claude Code plugin bundle & full PR/release audit

- Audited all GitHub PRs, issues, tags, and releases: all 9 PRs (`#2`, `#4`, `#5`, `#7`, `#9`, `#10`, `#11`, `#12`, `#13`) remain **OPEN drafts** (0 merged, 0 closed, 0 tags/releases). Issue `#1` is CLOSED; Issues `#3`, `#6`, and `#8` remain OPEN. Hosted CI run `#52237598276` (`ccfd836`) also passed (6th consecutive green run).
- Re-ran `python3 tools/release_preflight.py`: exit `3` / `BLOCKED` (`publishable_version=false`, `license_selected=false`). No version is ready for public release yet.
- Built self-contained draft Claude Code plugin bundle at `integrations/claude/plugin/` following the official Claude Code plugin manifest specification:
  - `.claude-plugin/plugin.json` (`name`: `ai-code-reviewer`, `version`: `0.1.0.dev0`, strict `userConfig.python_executable`, no fabricated `license`, no `CLAUDE.md` at plugin root).
  - `.mcp.json` launching `${user_config.python_executable} -m reviewer.mcp_server` with `AICODE_REVIEW_ROOT=${CLAUDE_PROJECT_DIR}`.
  - `skills/ai-code-review/SKILL.md` (synced with `skills/ai-code-review/SKILL.md`, using absolute repo doc link) and `README.md`.
  - Updated `integrations/README.md` Section 3 with a pointer to the plugin bundle.
  - Added `tests/test_claude_plugin.py` (4 tests covering manifest/userConfig schema, skill drift, and a real MCP stdio 8-tool launch test).
- Verified on Linux Python 3.12.16: `python3 tools/validate_fixtures.py` passed (`10` records); `python3 -W error::ResourceWarning -m unittest discover -s tests` → **`164` run, `164` passed, `0` skipped, `0` failed** (`8.544s`).
- Native `claude plugin validate` / `claude --plugin-dir` is **NOT RUN** (`claude` CLI not installed in this VM).
- Pushed `83f94d64b4d4f00e32046ccd7e175dae47a1e88a` to PR `#12`; merged into PR `#13`. Run `#52520234284` queued right after push.
- Next: validate and test the plugin inside a real Claude Code CLI session, confirm run `#52520234284` green, re-run Windows matrix + wheel build on `83f94d6`, and decide on merging the draft PR stack to `main` (and license/version decisions).

## 2026-12-29 — consolidate stack onto `main` and delete all extra branches

- Per explicit owner authorization, verified every branch's ancestry against `docs/portable-agent-handoff-20261121` (`057b5e7`, hosted CI run `#52520364622` green):
  - `main`, `#2`, `#4`, `#5`, `#7`, `#9`, `#11`, `#12` were all strictly `0` commits ahead (pure ancestors).
  - PR `#10` (`900e64a`) diffed against cherry-pick `f80782d`: `reviewer/gitdiff.py`, `tests/test_local_reviewer.py`, and `tests/test_worktree.py` are byte-for-byte identical (only 1-word phrasing/blank-line delta in `docs/REPAIR_AND_CI.md`).
- Merged `docs/portable-agent-handoff-20261121` into `main` with `--no-ff` as `7871ce2a90ea92934652ea9fa452a8f583ead69a` and pushed `main` (no force-push).
- Verified `main` (`7871ce2`): `python3 tools/validate_fixtures.py` passed (`10` records); `python3 -W error::ResourceWarning -m unittest discover -s tests` → **`164` run, `164` passed, `0` skipped, `0` failed** (`8.028s`); hosted GitHub Actions run `#52520947546` (job `162489961494`, runner `1000048168`, `8` steps) → **`completed/success`**.
- PR `#2` auto-marked `MERGED`; closed PRs `#4`, `#5`, `#7`, `#9`, `#10`, `#11`, `#12`, `#13` with consolidation comments referencing `7871ce2`.
- Deleted all 9 non-`main` remote branches and 2 non-`main` local branches. Verified only `main` remains locally and on GitHub, with `0` open PRs.
- Repository stays private, `0.1.0.dev0`, unlicensed, unreleased.
- Next: test `integrations/claude/plugin/` in real Claude Code CLI, re-run Windows Python 3.11/3.12/3.14 matrix + wheel build on `main`, and resolve license/version/benchmark gates before any public release.

## 2026-12-29 — Phase 1 AI review core (`ai-review` CLI) & Claude `/ai-code-reviewer:review` plugin

- Created branch `feat/phase1-ai-review-core` from `main` (`d3da757`) to close the core gap toward a CodeRabbit CLI / Codex `/review` replacement while keeping MCP strictly read-only and zero external dependencies (stdlib only).
- Added:
  - `reviewer/context_builder.py` (`commit`/`staged`/`unstaged`/`worktree` scopes, `--unified=3`, bounded surrounding file excerpts with symlink-escape denial, `AGENTS.md`/`CLAUDE.md`/`.ai-code-reviewer.md` guidance, static pre-checks, and `SEC001` secret blocking before upload).
  - `reviewer/providers.py` (`AnthropicProvider`, `OpenAICompatProvider`, `OllamaProvider`; HTTPS enforced for non-loopback, redirect denial, `HTTPError` body closure, sanitized errors).
  - `reviewer/ai_reviewer.py` (two-stage Finder → Verifier → Grounder pipeline reusing `experiment._parse_response`, honest `FAILED_UNVERIFIED` degradation on verifier failure, Markdown formatter).
  - `reviewer/cli.py` `ai-review` subcommand (`--plan`, `--no-verifier`, `--confirm-upload`, `--confirm-share-with-local-model`, `--format markdown|json`, `--fail-on`).
  - Upgraded `integrations/claude/plugin/` with read-only `agents/finder.md`, `agents/verifier.md` (`disallowedTools: Write, Edit, NotebookEdit`, no unsupported plugin agent fields), `skills/review/SKILL.md` (`/ai-code-reviewer:review`), and updated `README.md`.
  - `tests/test_ai_reviewer.py` (13 offline tests) and extended `tests/test_claude_plugin.py` (1 new test).
- Verified on Linux Python 3.12.16: `python3 tools/validate_fixtures.py` (`10` records OK); `python3 -W error::ResourceWarning -m unittest discover -s tests` → **`178` run, `178` passed, `0` skipped, `0` failed** (`11.218s`).
- Live LLM API calls and native Claude Code CLI plugin validation remain **NOT RUN** (no live spend or `claude` CLI in this VM).
- Next: review draft PR for `feat/phase1-ai-review-core`, test `/ai-code-reviewer:review` in real Claude Code CLI, run a consented live BYOK benchmark vs CodeRabbit/Codex, and proceed to Phase 2 (installed static linter wrappers) / Phase 3 (GitHub Action PR comments).

## 2026-12-29 — Phase 2 opt-in external static analyzer wrappers (`analyze` CLI & `ai-review --analyzers`)

- Verified Phase 1 PR `#14` (`feat/phase1-ai-review-core` @ `c60eab9`) passed hosted GitHub Actions run `#52529254977`.
- Created branch `feat/phase2-static-analyzers` from `feat/phase1-ai-review-core` (`c60eab9`).
- Added:
  - `reviewer/analyzers.py`: opt-in read-only wrappers for `ruff`, `mypy`, `bandit`, `semgrep`, `gitleaks`, `eslint`, `tsc`, and `go_vet` with `shell=False`, strict timeouts, bounded output spooling, symlink-escape rejection, `gitleaks` secret redaction, `semgrep` offline/no-metrics local-config requirement, `--allow-repo-tools` trust gate for `mypy`/`eslint`/`tsc`/`go_vet`, and `in_diff` line tagging.
  - `reviewer/context_builder.py`: added `read_diff_identity()` (for standalone `analyze` without `_sensitive()` aborting `gitleaks`) and optional analyzer execution/fields on `ReviewContext`.
  - `reviewer/ai_reviewer.py`: feeds `[BEGIN EXTERNAL ANALYZER EVIDENCE]` into Finder & Verifier prompts and renders `## External analyzers` in Markdown/JSON reports.
  - `reviewer/cli.py`: added `analyze` subcommand (zero AI calls) and `--analyzers` / `--allow-repo-tools` / `--semgrep-config` / `--analyzer-timeout` on `ai-review`.
  - `integrations/claude/plugin/README.md`: documented optional `analyze` and `--analyzers` CLI usage.
  - `tests/test_analyzers.py`: 12 offline tests covering all 8 parsers (including `go vet -json` stderr preamble), trust/config/symlink gates, deep-JSON recursion, timeout/output caps, AI-review integration, and `analyze` CLI.
- Verified on Linux Python 3.12.16: `python3 tools/validate_fixtures.py` (`10` records OK); `python3 -W error::ResourceWarning -m unittest discover -s tests` → **`190` run, `190` passed, `0` skipped, `0` failed** (`12.436s`); real `ruff 0.17.5` and `mypy 2.4.1` smoke test passed on a disposable snippet (`bandit`/`gitleaks` honestly reported `NOT_INSTALLED`).
- Not run: native `claude` CLI validation, live BYOK LLM calls, Windows matrix/wheel build, and live `bandit`/`semgrep`/`gitleaks`/`tsc` binaries (absent in VM).
- Next: review draft PR `#14` and the draft Phase 2 PR, test in real Claude Code CLI / live BYOK run with owner consent, and build Phase 3 (GitHub Action sticky PR summary + deduplicated inline comments).

## 2026-12-29 — Phase 3 GitHub PR publisher (`pr-publish` CLI & `pr-ai-review.yml.example`)

- Verified Phase 2 PR `#15` (`feat/phase2-static-analyzers` @ `19dba26`) passed hosted GitHub Actions run `#52550863511`.
- Created branch `feat/phase3-github-pr-publisher` from `feat/phase2-static-analyzers` (`19dba26`).
- Added:
  - `reviewer/github_pr.py`: stdlib-only sticky PR summary (`<!-- ai-code-reviewer:summary:v1 -->`) + fingerprinted inline review comment deduplication (`<!-- ai-code-reviewer:fp:<hex16> -->`), always submitting `event: "COMMENT"` (never `APPROVE`/`REQUEST_CHANGES`), denying redirects, enforcing HTTPS for non-loopback, scrubbing secret/sensitive text, and defaulting to dry-run (`api_calls=0`).
  - `reviewer/cli.py`: added `pr-publish` subcommand (dry-run by default; requires `--publish` and `GITHUB_TOKEN`), expanded `_read_review_file(..., max_bytes=256_000)` for `pr-publish`, and caught `GitHubPublishError`.
  - `integrations/github/pr-ai-review.yml.example`: SHA-pinned, fork-safe `pull_request` (never `pull_request_target`) workflow example running strictly from trusted base checkout; NOT enabled in `.github/workflows/`.
  - `integrations/README.md`: added pointer to `pr-ai-review.yml.example` and `pr-publish`.
  - `tests/test_github_pr.py` (6 offline tests incl. disposable loopback HTTP server) + extended `tests/test_push_pr_integrations.py` (1 new test + SHA-pin check).
- Verified on Linux Python 3.12.16: `python3 tools/validate_fixtures.py` (`10` records OK); `python3 -W error::ResourceWarning -m unittest discover -s tests` → **`197` run, `197` passed, `0` skipped, `0` failed** (`14.286s`).
- Not run: live GitHub PR comment posting, live BYOK LLM calls, native `claude` CLI validation, Windows matrix/wheel build, and Phase 4 ReviewBench scoring.
- Next: live-test PRs `#14`/`#15`/`#16` on a disposable repo (Issues `#3`, `#6`, `#8`) and run Phase 4 ReviewBench vs CodeRabbit/Codex.

## 2026-12-29 — Merged PRs `#14`, `#15`, and `#16` into `main`

- Per explicit owner authorization ("Merge it"), marked ready, retargeted `#15` and `#16` to `main`, and merged all three cleanly in order:
  - PR `#14` (`feat/phase1-ai-review-core` @ `c60eab9`) → `30ed2b335c0e821c1a795228b97654f3f84ab38a` (CI run `#52577283082` **success**)
  - PR `#15` (`feat/phase2-static-analyzers` @ `19dba26`) → `e566f2e7eea9683eec18dce2d3100fccca07facb` (CI run `#52577306236` **success**)
  - PR `#16` (`feat/phase3-github-pr-publisher` @ `1052a65`) → `08dbf5d71c46b91440e5b54efa5570d91dd63ad5` (CI run `#52577328210` **success**)
- Pulled `main` (`08dbf5d`) and verified locally on Linux Python 3.12.16: `python3 tools/validate_fixtures.py` (`10` records OK); `python3 -W error::ResourceWarning -m unittest discover -s tests` → **`197` run, `197` passed, `0` skipped, `0` failed** (`11.543s`).
- `0` open PRs remain. Merged feature branches left intact pending owner decision.
- `python3 tools/release_preflight.py` remains `BLOCKED` (exit `3`: `0.1.0.dev0`, no license selected).
- Next: live smoke testing on a disposable repo (Issues `#3`, `#6`, `#8`), Phase 4 ReviewBench evaluation vs CodeRabbit/Codex, Windows matrix/wheel build, and owner license/version decision before any publish.

## 2026-12-30 — Sync local `main`, fix Python 3.14 deep-JSON test compatibility, Windows 3-runtime matrix, and docs sync

- Synced local `main` (`db36d5e` -> `319984c`) and pruned 9 deleted remote branches. Verified `0` open PRs on GitHub.
- Ran `claude plugin validate ./integrations/claude/plugin --strict --json` (`2.1.357 (Claude Code)`): `success: true`, `errors: []`, `warnings: []` (directory checks note missing `LICENSE` and `icon`).
- Re-running the Windows matrix on `main` (`319984c`) passed on Python 3.11.15 and 3.12.10 (`197` run, `4` expected Windows symlink/POSIX-path skips) and exposed `2` Python 3.14.5 failures (`test_deeply_nested_model_json_is_sanitized` and `test_deeply_nested_http_response_is_sanitized`) because Python 3.14 parses deeper JSON without `RecursionError`.
- Created branch `fix/py314-compat-and-docs-sync` from `319984c`:
  1. Updated `tests/test_experiment.py`, `tests/test_ollama.py`, and `tests/test_agent_review.py` (caught by Linux Python 3.14.11 CI run `#52744380655` where `json.dumps` serialized 10k-deep nesting and tripped `AGENT_REVIEW_TOO_LARGE`) to verify safe rejection across Python 3.11, 3.12, and 3.14+.
  2. Expanded `.github/workflows/validate.yml` to run a Python `["3.11", "3.12", "3.14"]` matrix with `-W error::ResourceWarning`.
  3. Synced stale `README.md`, `CLAUDE.md`, `docs/HANDOFF.md`, `docs/HANDOFF_STATE.json`, and `docs/VERIFICATION.md` with the post-PR #14–#16 `main` state.
- Verified across all 3 Windows runtimes (`-W error::ResourceWarning` + `tools/validate_fixtures.py`):
  - Python 3.11.15: `197` run, `193` passed, `4` skipped, `0` failed (`55.670s`); `10/10` fixtures OK.
  - Python 3.12.10: `197` run, `193` passed, `4` skipped, `0` failed (`57.500s`); `10/10` fixtures OK.
  - Python 3.14.5: `197` run, `193` passed, `4` skipped, `0` failed (`53.645s`); `10/10` fixtures OK.
- Not run: wheel/sdist build (`setuptools`/`build`/`wheel` absent), interactive `/ai-code-reviewer:review` session, live BYOK LLM calls, live `pr-publish --publish`.
- Next: open draft PR for `fix/py314-compat-and-docs-sync`, then create `feat/phase4-reviewbench-harness` for the Phase 4 offline evaluation harness and clean-change controls.

## 2026-12-30 — Phase 4 offline ReviewBench evaluation harness & clean-change controls

- Verified draft PR `#17` (`fix/py314-compat-and-docs-sync` @ `6593491`) passed all 3 GitHub Actions jobs (`metadata (3.11)`, `metadata (3.12)`, `metadata (3.14)` in run `#52744811156`).
- Created stacked branch `feat/phase4-reviewbench-harness` from `6593491`.
- Added:
  - `benchmarks/controls.json`: 5 synthetic clean-change negative controls (`C01`–`C05`) across Python, TypeScript, and Markdown (`expected_findings: []`).
  - `benchmarks/evaluation/result.schema.json`: updated `case_id` pattern to `^(?:V|C)[0-9]{2}$` so clean controls share the common result schema.
  - `tools/validate_fixtures.py`: added `validate_controls()` while preserving `validate_cases()`.
  - `reviewer/benchmark.py`: strict result-record validator (enforces pinned SHAs, schema, recursion bounds, and `_sensitive()` secret checks), `NOT_RUN` skeleton generator, disposable Git clean-control runner, offline local-snapshot case runner (never fetches or executes repo code), and blind precision/recall/F1/high-severity-miss/clean-false-alarm/token/cost scorer (`benchmark-scorecard-v1`).
  - `reviewer/cli.py`: added `benchmark-init`, `benchmark-controls`, and `benchmark-score`.
  - `tests/test_benchmark.py` and extended `tests/test_validate_fixtures.py`.
- Verified across all 3 Windows runtimes (`-W error::ResourceWarning` + `tools/validate_fixtures.py`):
  - Python 3.11.15: `206` run, `202` passed, `4` skipped, `0` failed (`59.101s`); `10` cases + `5` controls OK.
  - Python 3.12.10: `206` run, `202` passed, `4` skipped, `0` failed (`58.460s`); `10` cases + `5` controls OK.
  - Python 3.14.5: `206` run, `202` passed, `4` skipped, `0` failed (`92.402s`); `10` cases + `5` controls OK.
  - `py -3.12 -m reviewer benchmark-controls --format markdown --fail-on-false-alarm`: exit `0` (`0 / 5` clean false alarms).
- Not run: live ReviewBench runs against external LLMs / CodeRabbit / Codex, interactive `/ai-code-reviewer:review`, live `pr-publish --publish`, and Windows wheel/sdist build (`setuptools`/`build` absent).
- Next: verify Phase 4 draft PR CI green, then await owner review/merge of PR `#17` + Phase 4 PR and explicit consent for live LLM/competitor runs and license/version decisions.

## 2026-12-31 — Sync verification, Python 3.13 run, loopback proxy & finite-cost fixes

- Verified local repository matches `origin` (clean worktree, no stashes, no extra worktrees): `main` @ `319984c`, draft PR `#17` (`fix/py314-compat-and-docs-sync` @ `6593491`, CI `#52744811156` green 3/3), draft PR `#18` (`feat/phase4-reviewbench-harness` @ `cc2abad`, CI `#52745509907` green 3/3). Three merged phase branches remain on remote pending owner cleanup.
- Baseline Python 3.13.17 (Git 2.56.1) run exposed `1` real bug: `test_loopback_http_client_posts_comment_event_denies_redirect_and_hides_token` failed with `GITHUB_HTTP_400` because `reviewer/github_pr.py` did not bypass environment proxies on loopback hosts (unlike `providers.py`/`ollama.py`). Code audit also found `reviewer/benchmark.py` accepted non-finite (`NaN`/`Inf`) `cost_usd`.
- Fixes applied on `feat/phase4-reviewbench-harness`:
  1. `reviewer/github_pr.py`: extracted `_is_loopback_host()`, bypassed env proxies via `urllib.request.ProxyHandler({})` for loopback targets, and normalized 3xx `HTTPError` responses to `GITHUB_REDIRECT_DENIED` (with response body closed).
  2. `reviewer/benchmark.py`: rejected non-finite `cost_usd` (`math.isfinite`).
  3. Added regression tests in `tests/test_github_pr.py` and `tests/test_benchmark.py`.
- Updated `docs/HANDOFF.md`, `docs/HANDOFF_STATE.json` (populated `draft_prs` for `#17`/`#18` and updated `latest_ci_run` to `#52745509907`), and `docs/VERIFICATION.md`.
- Verification on Windows Python 3.13.17 (Git 2.56.1):
  - `python tools/validate_fixtures.py`: OK (`10` cases + `5` controls).
  - `python -m reviewer benchmark-controls --format markdown --fail-on-false-alarm`: exit `0` (`0` false alarms).
  - `python -W error::ResourceWarning -m unittest discover -s tests`: **`207` run, `203` passed, `4` skipped, `0` failed** (`122.941s`; skips: 2 Windows symlink + 2 POSIX non-UTF-8).
  - `python tools/release_preflight.py`: exit `3` / `BLOCKED` (`publishable_version`, `license_selected`).
- Not run (blocked on owner authorization or missing local tools): merging PRs `#17`/`#18`, deleting the 3 merged remote phase branches, live BYOK LLM calls, interactive `/ai-code-reviewer:review` (`claude`/`codex`/`ollama` absent), live `pr-publish --publish`, live ReviewBench runs against CodeRabbit/Codex, and Windows wheel/sdist build (`setuptools`/`build`/`wheel` absent).
- Next: await owner authorization to push/merge draft PRs `#17` and `#18`, clean up merged remote branches, and run consented live QA / license & version selection.

## 2026-12-31 — PRs #17–#20 merged, live packaging/analyzer/PR-publish/Gemini QA, and V01–V10 baseline

- Merged PR `#17`, PR `#18` (incl. `0ba53e9`), PR `#19` (Node 24-native `actions/checkout@v7.0.1` + `actions/setup-python@v7.1.0`, zero deprecation annotations), and PR `#20` (6-job matrix: Linux `3.11`/`3.12`/`3.13`/`3.14`, Windows `3.12`, macOS `3.12`) into `main` (`7c1634d`). Fixed `reviewer/mcp_server.py` `_path()` root canonicalization (8 MCP failures on macOS `/var`→`/private/var` and Windows 8.3 paths) and APFS `EILSEQ` skips in `test_push_pr_cli.py`/`test_worktree.py`. `main` CI `#52923545312` passed `6/6`.
- Windows clean-venv packaging QA (`83b709b`): built sdist (`188,822`B) and wheel (`77,726`B) from `git archive HEAD`; fresh venv install verified `ai-code-reviewer --help`, `review` (`PY002`), `benchmark-controls` (`0/5`), and `ai-code-reviewer-mcp` (`8` tools). Owner confirmed keeping repo private, unlicensed, and `0.1.0.dev0`.
- Live external analyzers (isolated scratch venv): `ruff 0.17.8`, `mypy 2.5.0`, `bandit 1.9.4` detected `5/5` findings (`in_diff: true`, incl. `bandit:B602` HIGH) on `vuln.py`; clean controls `C02`–`C05` had `0` findings while `C01` had `4` noisy low/medium lint hits (`I001`, `B105`, `B607`, `B603`).
- Live `pr-publish --publish` on private disposable `samjuniors/ai-code-reviewer-pr-smoke#1`: sticky summary `CREATED` → `UPDATED` (`8247638581`), inline dedup verified (`2` posted → `2` skipped), `COMMENTED`-only review (`6571588938`), clean coexistence with CodeRabbit/Codex bots.
- Live two-stage `ai-review` with `gemini-3.5-flash-lite` via `openai-compat` (`gemini-2.5-flash` returned `404` deprecated for new users): PR `#1` caught `app.py:8` `shell=True` HIGH (ignored dead `verify = False`) and updated sticky summary + posted `1` AI inline comment (`2` static deduplicated). Clean controls `C01`–`C05` scored `0/5` false alarms (`C04` Verifier dropped `1` Finder FP).
- Live `V01`–`V10` ReviewBench fetch + baseline (pinned exact SHAs in scratch, zero code execution): static `SEC001` caught `2` HIGH findings on `V10`; live Gemini (`max_context_chars=24000`) completed `5/10` (`V01`–`V04`, `V06`, `0` kept; Verifier dropped `4` + `1` ungrounded) and hit `diff_exceeds_budget` on `5/10` (`V05`, `V07`–`V10`).
- Created `fix/live-qa-polish` to accept UTF-8 BOM in `_read_review_file()` (PowerShell 5.1) and avoid escaping underscores inside inline-comment status backticks.
- Implemented chunked per-file diff review (`split_diff_by_file`, `build_review_chunks`, `run_chunked_ai_review`, `--max-chunks` default `8`, full-diff `_sensitive()` check before any chunk is returned) and balanced `VERIFIER_SYSTEM` (drop only when refuted by visible code / dead / misread / nit; never drop solely by assuming unseen caller invariants).
- Offline verification: `tests.test_ai_reviewer` (`14/14` passed, incl. `test_split_and_chunk_large_multifile_diff_with_full_secret_check`); `tests.test_github_pr` + `tests.test_push_pr_cli` (`12/12` passed, `1` Windows skip).
- Live re-benchmark (`gemini-3.5-flash-lite`, `max_chunks=6`): **`0` `diff_exceeds_budget` blocks** (`9/10` reviewed; `V10` rightly blocked by `detected_sensitive_material` in `0.4s`), **`6` grounded AI findings kept** (`V07`: 2 low, `V08`: 1 medium, `V09`: 2 high + 1 medium incl. undefined `emptyWorkspaceData` & async unhandled promise rejection); **`C01`–`C05`: `0/5` false alarms**.
- Next: verify PR `#21` 6/6 CI, merge to `main`, adjudicate `V01`–`V10` gold labels for blind `benchmark-score` vs CodeRabbit/Codex, and verify remaining analyzers/host plugins when available.

## 2026-12-31 — Remaining analyzers, provider limits, plugin load, first benchmark scores

- Branch `fix/semgrep-rule-id-path` from `main` (`3698a30`), uncommitted at time of writing.
- Ran `semgrep`, `gitleaks`, `eslint`, `tsc`, `go vet` live; fixed `semgrep` rule IDs exposing the local config path.
- Raised the external output limit to 16,000 tokens and sent OpenAI-compatible parameters to `api.openai.com`; the old limits cut off reasoning models.
- Scored Codex, `gemini-3.5-flash-lite` and `gemini-4-helium` against ReviewBench gold labels (`docs/EVALUATION.md`). Correction: flash-lite's earlier "undefined `emptyWorkspaceData`" finding on `V09` is false; the function is defined in the same file.
- Tests: 208 run, 204 passed, 4 skipped, 0 failed (Windows / Python 3.13, run per module). Fixture validator OK.
- Not run: Claude/GPT/Gemini Pro/CodeRabbit benchmarks, interactive `/ai-code-reviewer:review`, deletion of `samjuniors/ai-code-reviewer-pr-smoke`.

## 2027-01-02 — Live Claude Code plugin review and Claude benchmark

- PR `#22` CI passed 6/6 on `fff6049`. Owner signed in to the Claude CLI.
- `/ai-code-reviewer:review` ran end to end with Sonnet 5.6 and Opus 5.6; scores are in `docs/EVALUATION.md`.
- Fixed: MCP grounding refused diffs over 16,000 characters by default and hid the reason. Corrected the `C04` control, which had a real bug.
- Tests: 210 run, 206 passed, 4 skipped (Windows / Python 3.13, run per module).

## 2027-01-02 — Pre-release housekeeping (`chore/release-housekeeping-0.1.0`)

- Checked live GitHub state: PR `#22` (`fix/semgrep-rule-id-path` @ `55d5566`) had 5/6 CI jobs green (`macos-latest` queued, run `#53245687196`); open issues `#3`, `#6`, and `#8`. No merges, tags, license selection, version bump, or deletions executed.
- Branched `chore/release-housekeeping-0.1.0` from `55d5566`:
  - `MANIFEST.in`: included `CHANGELOG.md`, `integrations/claude/plugin/.claude-plugin/plugin.json`, and `integrations/claude/plugin/.mcp.json`.
  - `tools/release_preflight.py` & `tests/test_release_preflight.py`: enforced Claude `plugin.json` version parity with `pyproject.toml`/`__version__` and checked `CHANGELOG.md` presence; added `test_plugin_version_drift_blocks_preflight`.
  - `.github/workflows/validate.yml`: renamed workflow to `CI`, added `tags: ["v*"]`, and added tag-only `release_preflight.py` gate (kept `metadata` job id and SHA-pinned actions).
  - Created draft `CHANGELOG.md` (`0.1.0.dev0` unreleased).
  - Aligned `SECURITY.md`, `docs/PRIVACY.md`, `README.md`, `AGENTS.md`, `CLAUDE.md`, `docs/RELEASE_CHECKLIST.md`, `docs/HANDOFF.md`, and `docs/HANDOFF_STATE.json` with current shipped surfaces and live QA status.
- Verification (Windows / Python 3.13):
  - `python tools/validate_fixtures.py`: OK (`10` cases + `5` controls).
  - `python -W error::ResourceWarning -m unittest discover -s tests -v`: **`211` run, `207` passed, `4` skipped, `0` failed** (`126.650s`).
  - `python tools/release_preflight.py`: exit `3` (`BLOCKED` only on `publishable_version` and `license_selected`; `version_consistent: true`, `changelog_present: true`).
  - Packaging build (`setuptools`/`build`/`wheel`) and `claude plugin validate` not re-run in this session (absent from default PATH).
- Next: verify PR `#22` macOS CI, push/open PR for `chore/release-housekeeping-0.1.0`, complete Phase 4 benchmark minimum bar, and collect owner decisions (license, `0.1.0`, canonical repo slug, disclosure contact, publishing channel).

## 2027-01-02 — Merge PR #22 and rerun Gemini `C04` control

- PR `#22` (`fix/semgrep-rule-id-path` @ `55d5566`) completed 6/6 CI green (run `#53245687196`, `macos-latest` succeeded); merged into `main` as `b0b5446` and deleted remote `fix/semgrep-rule-id-path`.
- Live Gemini clean-control rerun (`GEMINI_API_KEY`, `openai-compat`):
  - `gemini-3.5-flash-lite` on corrected `C04`: **`COMPLETED`, `0` findings** (updated git-ignored `benchmarks/results/fl.json`).
  - `gemini-4-helium` on `C01`–`C03`: returned `ERROR` (30s probe on `C01` timed out with `status: FAILED`, `rc=4`); `C04`–`C05` remain `NOT_RUN`.
- Claude CLI was not on default `PATH` in this environment, so Sonnet `V05`–`V10` was not run here.
- Updated `docs/EVALUATION.md`, `docs/HANDOFF_STATE.json`, and `CHANGELOG.md`; pushed `chore/release-housekeeping-0.1.0` and opened PR against `main`.

## 2027-01-02 — Prepare `v0.1.0` release (MIT License, `PUBLIC` slug sync)

- Live `gh repo view` confirmed GitHub canonical slug is `samjuniors/ai-code-reviewer` (`PUBLIC`, `isSecurityPolicyEnabled: true`).
- Per owner selection:
  - Added MIT `LICENSE` at repo root and `integrations/claude/plugin/LICENSE`; updated `MANIFEST.in`.
  - Bumped version from `0.1.0.dev0` to `0.1.0` across `pyproject.toml`, `reviewer/__init__.py`, `integrations/claude/plugin/.claude-plugin/plugin.json`, and switched `reviewer/github_pr.py` `User-Agent` to `f"ai-code-reviewer/{__version__}"`.
  - Updated active docs/URLs to `samjuniors/ai-code-reviewer` (`PUBLIC`) and `SECURITY.md` to GitHub Private Vulnerability Reporting; keeping `samjuniors/ai-code-reviewer-pr-smoke` for now.
  - Updated `tests/test_claude_plugin.py` and `tests/test_release_preflight.py` (`release_preflight.py` now returns exit `0` / `METADATA_COMPLETE_EXTERNAL_GATES_PENDING`).
