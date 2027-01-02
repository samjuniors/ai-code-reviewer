# Validation protocol and results

**Pilot set:** [benchmarks/cases.json](../benchmarks/cases.json), a purposive subset of 10 from ReviewBench's public 25-PR test selection. These ten are **not random or representative**. The fixture metadata was pinned on 2026-11-07.

## Fair baseline protocol
1. Clone or materialize each PR's exact **base_sha** and **head_sha** in a disposable isolated review workspace. The current live PR head can differ; never silently substitute.
2. Give every reviewer the same PR title/body, diff, approved task details when available, and relevant repository context. Do not provide golden findings, benchmark rationale or scoring labels as inputs.
3. Record exact Codex, CodeRabbit and Claude configurations, versions, prompt/rules, context limits, runtime and cost. Distinguish Claude's local review from its managed Code Review service.
4. Before any paid calls, installs, external code execution, uploads or PR writes, obtain appropriate approval. Reading external source and running its install/tests are separate permissions. Default to no execution.
5. Capture raw outputs (separate, private and redact secrets), then convert findings into a common record. Store run failures as failures, not zero-finding success.
6. Blindly match observations against the benchmark labels and have a human adjudicate ambiguity; unverified reviewer claims are not automatically true.
7. Score precision, recall, F1, high-severity misses, false positives/PR, noise burden, coverage of explicit task requirements, verified evidence count, triage time, latency, and per-run cost.
8. Add separate negative/clean-change controls; this test subset mostly consists of cases with known issues, increasing the risk of overestimating usefulness.
9. Test fix-recheck only on controlled fixtures with reviewable, owner-approved patches.

## Metrics and caveats
- Precision = true-positive findings / all adjudicated findings; recall = matched reference issues / reference issues.
- F1 = 2 × precision × recall / (precision + recall), undefined when denominator is zero.
- Always report the scoring methodology; reference finding matching can vary by benchmark.
- Verification status: `unverified` (plausible assertion), `static_evidence` (supported by inspected code), `reproduced` (validated under authorized sandbox). Never claim reproduced merely for having generated a proposed test.
- Need blinding and independent developer feedback before any product marketing claim.
- A one-time leaderboard or vendor-reported benchmark is **secondary evidence**, not a direct test of this new product.

## Run record and offline Phase 4 harness
See [result schema](../benchmarks/evaluation/result.schema.json), [clean-change controls](../benchmarks/controls.json), and [results policy](../benchmarks/results/README.md). See the scored run below for what has and has not been run.

Offline CLI commands (zero model calls, zero network fetches, zero untrusted code execution):

- `python -m reviewer benchmark-init --reviewer <name> --include-controls`: generates `NOT_RUN` templates for `V01`–`V10` and `C01`–`C05`.
- `python -m reviewer benchmark-controls --format markdown --fail-on-false-alarm`: runs static checks against disposable local Git fixtures for `C01`–`C05` (`0` false alarms on `ai-code-reviewer-static`).
- `python -m reviewer benchmark-score --results <path>... --cases benchmarks/cases.json --references <refs.json>`: validates records against `result.schema.json` + pinned SHAs + secret checks and computes precision, recall, F1, high-severity misses, clean-control false alarms, tokens, and cost (`benchmark-scorecard-v1`).

## First scored runs (2026-12-31, Claude added 2027-01-02)

Gold labels: ReviewBench `golden/` (public, MIT), findings labelled `tp` only (136 across `V01`-`V10`; most were originally surfaced by LLM reviewers). Matching was done by meaning by Claude (Opus 5.6), one gold issue per finding, **not blinded and not human-confirmed**. An unmatched finding counts as a false positive even though it may be valid. Token use and cost were not captured. Raw records stay in git-ignored `benchmarks/results/`.

| Reviewer | Real PRs scored | Matched / reported | Precision | Recall | High-severity misses | Clean-control alarms |
| --- | --- | --- | --- | --- | --- | --- |
| Codex CLI `0.174.0` review (`gpt-6-luna`, high) | 10/10 | 12/13 | 0.86 (includes the control alarm) | 0.088 | 18 | 1 in 5 (`C05`) |
| Claude Code plugin + `claude-sonnet-5-6` | 4/10 | 9/13 | 0.69 | 0.273 | 4 | 0 in 5 |
| Claude Code plugin + `claude-opus-5-6` | 4/10 | 9/14 | 0.64 | 0.273 | 4 | 0 in 5 |
| `ai-review` + `gemini-3.5-flash-lite` | 9/10 (`V10` blocked by secret check) | 0/3 | 0.00 | 0.00 | 24 | 0 in 5 |
| `ai-review` + `gemini-4-helium` | 4/10 (free quota ran out) | 10/12 | 0.83 | 0.303 | 5 | NOT RUN |

Same four PRs (`V01`-`V04`), the only like-for-like comparison of all five:

| Reviewer | Matched / reported | Precision | Recall | F1 |
| --- | --- | --- | --- | --- |
| `ai-review` + `gemini-4-helium` | 10/12 | 0.83 | 0.303 | 0.44 |
| Claude Code plugin + `claude-sonnet-5-6` | 9/13 | 0.69 | 0.273 | 0.39 |
| Claude Code plugin + `claude-opus-5-6` | 9/14 | 0.64 | 0.273 | 0.38 |
| Codex CLI review | 6/6 | 1.00 | 0.182 | 0.31 |
| `ai-review` + `gemini-3.5-flash-lite` | 0/1 | 0.00 | 0.00 | N/A |

- Four small PRs are too few for any claim of superiority.
- With `--max-chunks 6`, flash-lite saw 6 of 38 chunks on `V07` and 6 of 9 on `V09`. Codex reviewed whole repositories.
- Codex ran read-only, web search off, on two synthetic linked commits with the pinned trees and no remote. On Windows, `--ignore-user-config` also needs `-c windows.sandbox="elevated"`; without it every command is rejected and Codex still exits `0` with no findings.
- Claude ran `/ai-code-reviewer:review` through a signed-in Claude Code `2.1.358`. Averages per PR: Sonnet 69 s, Opus 82 s. Estimated at API prices for the four PRs: $1.52 and $3.62. The adjudicator is also a Claude model, which is a possible bias.
- Some unmatched findings look valid. For example Sonnet, Opus and helium each reported that non-string `flags` crashes `validatePattern` on `V01`, which the gold labels do not contain.
- The original `C04` control had a real bug (`joinSafe` rejected every path under a filesystem root), which Codex, Sonnet and Opus all reported. It was corrected on 2027-01-02; Codex, Sonnet, Opus, and `gemini-3.5-flash-lite` were all rerun on it with 0 findings.
- `gemini-4-helium` clean controls attempted on 2027-01-02 returned `ERROR` on `C01`–`C03` (30s probe timed out with `status: FAILED`, `rc=4`); `C04`–`C05` remain `NOT_RUN`.
- NOT RUN: Claude on `V05`-`V10`, GPT via API (no key), Gemini Pro (free-tier quota is 0), CodeRabbit (Free plan gives summaries only, no line-by-line review).

## Primary references
- https://github.com/review-bench/ReviewBench/tree/main/corpus/test
- https://github.com/review-bench/ReviewBench/blob/main/docs/METHODOLOGY.md
- [Notion validation protocol](https://app.notion.com/p/4114f681d488812493a0c93a83150487)
