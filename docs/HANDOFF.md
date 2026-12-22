# Cross-agent development handoff — AI Code Reviewer

**Checkpoint:** 2026-12-22 (UTC / Asia/Kolkata). **Repository:** samjuniors/-ai-code-reviewer (private; remote redirects to `samjuniors/ai-code-reviewer`). **Stage:** active pre-release development; **NOT production-ready**. Git commits and live PR metadata remain authoritative.

## Read first

1. AGENTS.md and CLAUDE.md.
2. docs/HANDOFF_STATE.json and docs/CHECKPOINT_PROTOCOL.md.
3. docs/VERIFICATION.md, docs/DECISIONS.md, docs/ROADMAP.md, docs/RELEASE_CHECKLIST.md, docs/PRIVACY.md and SECURITY.md.
4. AGENT_REVIEW_EVIDENCE.md, REPAIR_AND_CI.md, ACTIONS_RUNNER_RECOVERY.md, ORBIT_HANDOFF.md and integrations/README.md.

## Live branch and PR state (checked 2026-12-22)

- main: db36d5ea188fa01ac8d192041bc6dc2d4bc95956.
- PR #10 feat/reviewer-quoted-path-hardening: head 900e64aca67e645b6322fd8e8d046245a1c50f59, draft/open.
- PR #11 feat/reviewer-public-beta-preflight: head 01d08c142c38cfeb3d99b31fe3872d4676f56bad, draft/open.
- PR #12 feat/reviewer-agent-evidence: head fedb08ccbcc4edcc6ff56d3ac6a7c4d89b06a6f4, draft/open.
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

## Verification (exact code commits)

| Runtime | Code commit | Full suite | Fixture validator | Notes |
| --- | --- | --- | --- | --- |
| Linux / Python 3.12.16 (Git 2.56.1) | fedb08c | 156 run, 156 passed, 0 skipped, 0 failed | 10 pinned fixture metadata records passed | Full suite; `-W error::ResourceWarning`; `test_disallow_symlink_escape` passed |
| Linux / Python 3.12.16 (Git 2.56.1) | 3d26a08 | 152 run, 152 passed, 0 skipped, 0 failed | 10 pinned fixture metadata records passed | Baseline before fedb08c; `test_disallow_symlink_escape` passed; disposable-repo `pre-push.example` hook smoke passed |
| Windows / Python 3.11.15 | 3d26a08 | 152 run, 151 passed, 1 skipped, 0 failed | 10 pinned fixture metadata records passed | Historical prior-head matrix; ResourceWarning treated as error |
| Windows / Python 3.12.10 | 3d26a08 | 152 run, 151 passed, 1 skipped, 0 failed | 10 pinned fixture metadata records passed | Historical prior-head matrix; ResourceWarning treated as error |
| Windows / Python 3.14.5 | 3d26a08 | 152 run, 151 passed, 1 skipped, 0 failed | 10 pinned fixture metadata records passed | Historical prior-head matrix; ResourceWarning treated as error |

The Windows skip is the symlink-boundary test because the Windows test user lacks symlink creation permission; that test passes on Linux. The fixture validator checks pinned metadata/integrity only; it is not an accuracy benchmark. These are local results, not hosted CI.

- Release preflight (at 3d26a08 on Linux) is intentionally BLOCKED with exit code 3 because publishable_version=false and license_selected=false. External release gates are not verified.
- GitHub Actions run #51103692696 for current code commit fedb08c failed before runner assignment (`runner_id=0`, empty runner name, `0` steps, job `157805309841`). Prior run #45565669782 (for 3d26a08) failed the same way, and earlier run #44273955874 cited failed account payments OR insufficient spending limit. Owner must inspect billing and rerun.
- Windows runtime matrix (Python 3.11/3.12/3.14) has not yet been re-run on fedb08c.
- Native Claude Code 2.1.307 acceptance remains NOT VERIFIED (the prior attempt did not complete an MCP tool call). Antigravity acceptance is NOT RUN.
- No real model quality benchmark, macOS test matrix, independent security review or public/commercial release signoff exists.

## Next safe work

1. Owner action: inspect the paying GitHub account's Billing & plans, payment status, Actions usage and spending cap (run #51103692696 on fedb08c still fails with `runner_id=0`, 0 steps); once resolved, rerun and verify a nonzero runner ID, executed steps, logs, fixture validation and full tests (issue #1).
2. Re-run the Windows Python 3.11/3.12/3.14 matrix on fedb08c (Linux Python 3.12.16 is now 156/156 with 0 skips).
3. Continue cross-host QA: synthetic, permission-scoped Claude Code and Antigravity MCP acceptance; no private source uploads or persistent MCP config changes without consent.
4. Minor audit follow-ups noted during Linux QA: consider `python3`/`python` fallback in `integrations/git-hooks/pre-push.example` and aligning `reviewer/worktree.py` `--name-only -z` decoding (`"replace"` vs `gitdiff.py`'s `"surrogateescape"`).
5. Only after privacy/cost approval, run real-model and blinded same-snapshot benchmarks against CodeRabbit/Codex/Claude, including clean controls and false-positive scoring.
6. Owner selects distribution/license, privacy/security obligations and release strategy. No public release until every gate in RELEASE_CHECKLIST.md is satisfied.

## Session-close rule

Before switching agents, update docs/HANDOFF_STATE.json, docs/HANDOFF.md, docs/VERIFICATION.md and append to docs/SESSION_LOG.md. Record exact commit, branch, PR, test runtime/command/result, skips, hosted CI state, untested items and next action. Do not commit secrets, raw private logs, private model output or customer source. See CHECKPOINT_PROTOCOL.md.
