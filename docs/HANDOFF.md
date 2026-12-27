# Cross-agent development handoff — AI Code Reviewer

**Checkpoint:** 2026-12-27 (UTC / Asia/Kolkata). **Repository:** samjuniors/-ai-code-reviewer (private; remote redirects to `samjuniors/ai-code-reviewer`). **Stage:** active pre-release development; **NOT production-ready**. Git commits and live PR metadata remain authoritative.

## Read first

1. AGENTS.md and CLAUDE.md.
2. docs/HANDOFF_STATE.json and docs/CHECKPOINT_PROTOCOL.md.
3. docs/VERIFICATION.md, docs/DECISIONS.md, docs/ROADMAP.md, docs/RELEASE_CHECKLIST.md, docs/PRIVACY.md and SECURITY.md.
4. AGENT_REVIEW_EVIDENCE.md, REPAIR_AND_CI.md, ACTIONS_RUNNER_RECOVERY.md, ORBIT_HANDOFF.md and integrations/README.md.

## Live branch and PR state (checked 2026-12-27)

- main: db36d5ea188fa01ac8d192041bc6dc2d4bc95956.
- PR #10 feat/reviewer-quoted-path-hardening: head 900e64aca67e645b6322fd8e8d046245a1c50f59, draft/open.
- PR #11 feat/reviewer-public-beta-preflight: head 01d08c142c38cfeb3d99b31fe3872d4676f56bad, draft/open.
- PR #12 feat/reviewer-agent-evidence: head 6edff2c9278eae95e8952bc39383819edbc9c079, draft/open.
- PR #13 docs/portable-agent-handoff-20261121: draft/open, based on PR #12. The docs branch is being advanced with merge commits so the handoff remains current.

**PR #10 / #12 history note:** The unique PR #10 Unicode source-line fix was applied to PR #12 as cherry-pick f80782d04d2dac9dbdf9389dbbcfdc236acfefd3. The code fix is present and tested in PR #12. The Git commit graphs remain distinct because it was cherry-picked; do not describe the code change as still missing, and do not force-push or reset either branch.

No draft PR has been merged into main. No release, public visibility change, tag, license selection, paid model call, or external source upload is authorized.

## Product state and boundaries

- Python 3.11+ local-first standalone reviewer with deterministic Git/static checks, staged/unstaged tracked-worktree review, explicit task-scope policy, optional Ollama CLI experiment, host-authored finding grounding, repair/CI guidance, opt-in hook/PR examples and eight read-only MCP tools.
- The reviewer itself does not invoke an LLM through MCP, edit source, execute project tests, write Orbit state, approve a review, or authorize a merge.
- Host-supplied AI findings remain hypotheses. Exact SHA/diff/path/line grounding does not establish semantic correctness, model provenance, independent review roles or a verified fix.
- Ollama is still mock-tested and tested against a fake local HTTP server. No trusted real model has been used and no review-quality score has been established.
- Orbit is optional. No production Orbit ledger or task state is mutated by the reviewer.
- No GitHub App, authenticated PR commenting, autonomous repair/test loop, cloud model adapter or measured CodeRabbit superiority is established.

## Latest code changes

1. PR #10 Unicode line-separator hardening was applied to PR #12 as f80782d. The Git diff parser treats LF as the patch record delimiter and preserves U+0085, U+2028/U+2029, vertical tab, form feed and embedded CR within one added source line. Regression tests cover direct parsing, committed diffs and staged worktree reviews.
2. Commit 70b25f3 closes urllib HTTPError response bodies on all error paths while preserving redirect denial. A regression test verifies that the response stream is closed. This removes Python 3.14's implicit-cleanup ResourceWarning without weakening the redirect boundary.
3. Commit 11227c9 streams Git command output into a bounded temporary file and kills the producer before writing beyond the configured cap. Regression coverage asserts that oversized output is stopped and temporary storage stays within the limit.
4. Commit f4de8ed replaces the flaky loopback 302 redirect test with deterministic redirect-handler and opener-configuration tests. The loopback HTTP 200 transport test remains, and the no-redirect behavior is now tested without a race-prone socket response.
5. Commit 6191869 shares the known-provider token patterns between the static engine and the AI-input safety gate. SEC001 now flags GitHub fine-grained/legacy token shapes and OpenAI `sk-` keys on added lines; report evidence withholds matched source text. Regression tests cover detection, short-placeholder controls and input-packet blocking.
6. Commit de411ee hardens MCP stdio parsing: a size-bounded, deeply nested JSON frame that triggers `RecursionError` is returned as a JSON-RPC parse error instead of terminating the server. A regression confirms the next valid ping still succeeds.
7. Commit 3d26a08 sanitizes the same recursion-depth failure across policy JSON, CI-triage JSON and saved review-report loaders. Each CLI path now returns its bounded error instead of exposing a traceback.
8. Commit fedb08c closes the `SEC001` parity bug in `reviewer/fix_cycle.py` by adding `MORE_SECRETS` to `MATCH_RULE["SEC001"]` (so `fix-recheck` continues reporting `STILL_DETECTED` when GitHub/OpenAI tokens remain in the file), aligns `reviewer/pr_checks.py`'s `_safe_markdown()` to strip C1 controls (`127..159`) and Unicode line/paragraph separators (`U+2028`, `U+2029`), and catches `RecursionError` in `reviewer/agent_review.py`, `reviewer/ollama.py`, and `reviewer/experiment.py`. Four regression tests were added/extended (156 total tests).
9. Commit 6edff2c fixes non-UTF-8 POSIX filename handling across CLI JSON/Markdown output (`reviewer/cli.py` uses `ensure_ascii=True` for JSON and `_utf8_safe()` for Markdown) and PR summaries/annotations (`reviewer/pr_checks.py` replaces lone surrogates with `U+FFFD`), aligns `reviewer/worktree.py` NUL-delimited path decoding with `reviewer/gitdiff.py` (`surrogateescape` so distinct invalid-UTF-8 filenames do not collide), and adds a `python3` fallback to `integrations/git-hooks/pre-push.example`. Three regression tests added (159 total tests).

## Verification (exact code commits)

| Runtime | Code commit | Full suite | Fixture validator | Notes |
| --- | --- | --- | --- | --- |
| Linux / Python 3.12.16 (Git 2.56.1) | 6edff2c | 159 run, 159 passed, 0 skipped, 0 failed | 10 pinned fixture metadata records passed | Full suite; `-W error::ResourceWarning`; 8-tool MCP stdio smoke + boundary denials passed; `python3`-only `pre-push.example` & multi-ref/NFF/deletion/`--no-verify` + non-UTF-8 `pr-check` matrix passed |
| Linux / Python 3.12.16 (Git 2.56.1) | fedb08c | 156 run, 156 passed, 0 skipped, 0 failed | 10 pinned fixture metadata records passed | Prior head; `test_disallow_symlink_escape` passed |
| Windows / Python 3.11.15 | 3d26a08 | 152 run, 151 passed, 1 skipped, 0 failed | 10 pinned fixture metadata records passed | Historical prior-head matrix; ResourceWarning treated as error |
| Windows / Python 3.12.10 | 3d26a08 | 152 run, 151 passed, 1 skipped, 0 failed | 10 pinned fixture metadata records passed | Historical prior-head matrix; ResourceWarning treated as error |
| Windows / Python 3.14.5 | 3d26a08 | 152 run, 151 passed, 1 skipped, 0 failed | 10 pinned fixture metadata records passed | Historical prior-head matrix; ResourceWarning treated as error |

The Windows skip is the symlink-boundary test because the Windows test user lacks symlink creation permission; that test passes on Linux. Wheel build was **not run** on Linux because `setuptools` is not installed in the system Python environment. The fixture validator checks pinned metadata/integrity only; it is not an accuracy benchmark. These are local results, not hosted CI.

- Release preflight (last run at 3d26a08 on Linux) is intentionally BLOCKED with exit code 3 because publishable_version=false and license_selected=false. External release gates are not verified.
- Hosted GitHub Actions **PASSED** on `6edff2c`! Run `#52114064516` (`metadata` job `161143476620`, runner `1000046176` / `GitHub Actions 1000046176`, `2026-12-27T13:15:24Z` → `13:15:33Z`) ran and passed all steps including `Validate fixture records` and `Unit tests`. Prior pre-runner billing failures (`#51103692696`, `#51104133405`, `#45565669782`) are superseded; owner may review and close Issue `#1`.
- Windows runtime matrix (Python 3.11/3.12/3.14) has not yet been re-run on `6edff2c`.
- Native Claude Code 2.1.307 acceptance remains NOT VERIFIED (the prior attempt did not complete an MCP tool call). Antigravity acceptance is NOT RUN. `claude`, `codex`, and `ollama` CLIs are not installed in this Linux VM.
- No real model quality benchmark, macOS test matrix, independent security review, SHA-pinned third-party Actions in `pr-review.yml.example`, or public/commercial release signoff exists.

## Next safe work

1. Owner review: close Issue `#1` after confirming hosted green run `#52114064516` on `6edff2c` (and verify PR `#13` CI run after this push).
2. Re-run the Windows Python 3.11/3.12/3.14 matrix and wheel/sdist build on `6edff2c`.
3. Continue cross-host QA: synthetic, permission-scoped Claude Code and Antigravity MCP acceptance; no private source uploads or persistent MCP config changes without consent.
4. Before activating `integrations/github/pr-review.yml.example` on a real repo, test it on a disposable GitHub repository (same-repo + fork PRs) and SHA-pin `actions/checkout` and `actions/setup-python`.
5. Only after privacy/cost approval, run real-model and blinded same-snapshot benchmarks against CodeRabbit/Codex/Claude, including clean controls and false-positive scoring.
6. Owner selects distribution/license, privacy/security obligations and release strategy. No public release until every gate in RELEASE_CHECKLIST.md is satisfied.

## Session-close rule

Before switching agents, update docs/HANDOFF_STATE.json, docs/HANDOFF.md, docs/VERIFICATION.md and append to docs/SESSION_LOG.md. Record exact commit, branch, PR, test runtime/command/result, skips, hosted CI state, untested items and next action. Do not commit secrets, raw private logs, private model output or customer source. See CHECKPOINT_PROTOCOL.md.
