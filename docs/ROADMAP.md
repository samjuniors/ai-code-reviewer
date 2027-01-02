# Roadmap — bounded v0.1 development and validation gates

> **Current checkpoint (2026-12-30):** Phases 1–3 (PRs `#14`–`#16`) are merged on `main` (`319984c`, hosted CI green). Draft PR `#17` (`fix/py314-compat-and-docs-sync`) adds a `3.11`/`3.12`/`3.14` CI matrix and Python 3.14 deep-JSON test compatibility; `feat/phase4-reviewbench-harness` adds synthetic clean-change controls (`benchmarks/controls.json`) and the offline ReviewBench scorer (`reviewer/benchmark.py`). Live model benchmarks, interactive Claude sessions, and release preflight (version/license) remain open.

This is a proposal, **not** a scheduled delivery plan. No release has been produced.

## R0 — research foundation (previous)
- [x] Source-backed competitor landscape in Notion.
- [x] Ten curated ReviewBench PR cases with exact base/head commits.
- [x] Fixture metadata validator and CI specification.
- [x] Run CI on GitHub and confirm green. (run `#52114064516` on PR `#12` `6edff2c`, 2026-12-27; `main` run `#52577588219`)
- [x] Validate a set of clean-change controls to measure false alarms. (5 synthetic controls `C01`–`C05` in `benchmarks/controls.json`, offline static baseline `0` false alarms; live LLM controls still NOT RUN)

## R1 — external reviewer baselines
- [ ] Ensure an isolated, approved development environment and vendor access.
- [ ] Confirm tool versions, per-review billing and a spending cap.
- [ ] Run CodeRabbit, Codex and Claude against identical pinned snapshots. (Codex done; Claude on 4 of 10; CodeRabbit not run. See `EVALUATION.md`)
- [ ] Store raw logs outside git when sensitive; track redacted result records and scorecard.
- [ ] Blind-judge outputs against reference findings; manually review disputed labels.
- [ ] Evaluate precision, recall, high-severity miss rate, false positives/PR, triage time, wall time and cost.
- [ ] Record feasibility and go/no-go.

## R2 — product scope, only after evidence
- [ ] Interview at least ten potential users and recruit five willing pilot users.
- [ ] Decide a single measurable wedge and production runtime choices.
- [ ] Write a short PRD, threat model, data/privacy policy and acceptance tests.
- [ ] Set release/versioning policy and choose license.

## R3 — minimal reviewer proof of concept (development approved; release not approved)
- [x] Local CLI reviews committed diffs with explicit JSON task-scope policy (no semantic task verification).
- [x] Provider-neutral mock-tested experimental review interface with opt-in external-code-upload gate and input/output limits.
- [x] Initial local Ollama loopback adapter and explicit share-with-local-model CLI gate (mock-tested, live model NOT RUN).
- [ ] Verify local Ollama adapter against a genuine trusted local model and document data handling and host limitations.
- [ ] Hosted model adapter with verified destination/privacy handling, cost/time/token limits and explicit code upload consent.
- [x] Initial static severity findings with evidence pointers and verification-status labels.
- [x] Offline deterministic checks and disposable-Git tests; no implicit execution of untrusted code.
- [ ] Actual independent semantic correctness and task-acceptance verification (model backend **not connected**).
- [ ] Benchmark against **the same** scenarios and baselines.

## R4 — integrations, conditional
- [ ] GitHub Action with least-privilege permissions.
- [x] Read-only standalone MCP adapter and optional Orbit REVIEW evidence packet implemented on independent interoperability branch; no Orbit state mutation.
- [x] Codex, Claude Code and Antigravity config examples and portable skill; real-host compatibility still unverified.
- [ ] Execute native host handshake and tool calls with Codex, Claude Code, Antigravity and Orbit; validate permissions and correct task-ledger readback.
- [x] Read-only fix-task proposals, static post-fix recheck and CI evidence triage developed (v0.2 draft); actual host fix/test execution not implemented.
- [x] Staged/unstaged tracked-file inspection developed; untracked file content not included.
- [ ] Full autonomous repair with human-approved scope, real tests, independently verified resolution and bounded retries.
- [ ] Git provider bot/PR comments, pre-push opt-in hooks, checks and hosted reviews after integration QA.

## Development checkpoint — 2026-11-09
- Development branch `dev/v0.1.0-local-reviewer`; no merge or release.
- Initial local review engine and 13 prototype tests developed. Actual GitHub branch CI remains to be observed.
- Initial Actions failure before job steps is tracked in issue #1; do not claim a green CI gate.
- 2026-11-09: EGM-inspired contextual/independent reviewer protocol and offline `plan-ai` CLI added. 14 new experiment tests passed locally, not yet hosted CI.
- Optional local Ollama backend and `ai-review-local` command added; 23 new local tests passed with fake transport, a disposable loopback server and Git fixtures. This does not establish native model isolation or actual AI review accuracy.
- Next: hosted CI and real-host local model smoke test (owner consent), then optional cloud-provider adapter with actual cost controls and benchmark. Baseline comparisons remain NOT RUN.

### Validation gate
Require demonstrated meaningful improvement in review usefulness or task-intent coverage without unacceptable false positives, privacy risk or cost. If this fails, revisit the hypothesis rather than claim superiority.

## Interoperability checkpoint — 2026-11-09
- [ ] Run 21 newly added MCP protocol/configuration/permission tests and full suite on a clean checkout (not yet verified).
- [ ] Verify shared stdio MCP in actual Codex, Claude Code and Antigravity releases.
- [ ] Verify Orbit Core and independent reviewer coexist in one authorized host; confirm `orbit_state_written=false` before owner-reviewed evidence submission.
- [ ] Resolve existing GitHub Actions no-step job failures and gate all merges.
- The reviewer remains standalone. Do not duplicate its source in Orbit Core or install the EGM plugin as a prerequisite.

## Commercial quality gate — v0.2 draft (2026-11-09)

- CodeRabbit already has before-commit review, auto-fix workflows and PR checks. Feature parity alone is **not differentiation**.
- Current work targets reproducible, safe fix verification and failure-aware CI triage. They remain hypotheses, not a benchmark victory.
- GitHub ReviewBench now provides 219 public PRs / 19 languages and standard evaluation methodology. Current ten pinned pilot cases remain NOT RUN.
- See [market readiness](MARKET_VALIDATION.md) and [repair/CI workflow](REPAIR_AND_CI.md).
- [ ] Run full real-repo suite, debug no-step GitHub Actions and verify Codex/Claude/Antigravity/Orbit host integrations.
- [ ] Reproduce benchmark runs and compare CodeRabbit, Codex/Claude and our reviewer on identical source snapshots and evaluation method.
- [ ] Protect privacy, limit costs, enable approved fix actions and verify official PR integrations before marketing claims.

## Pre-push and PR integration checkpoint — v0.3 draft

- [x] Read-only Git pre-push update parser with explicit new-branch comparison base and conservative fail-closed gate; no hook installed.
- [x] Static GitHub PR summary/annotation renderer with output escaping and bounded reporting.
- [x] Least-privilege `pull_request` workflow and Git hook **examples**; not enabled in the repository.
- [ ] Run the new pre-push/PR suite in a full clean checkout and fix any discovered failures.
- [ ] Verify GitHub workflow against disposable PRs, including forks, SHA pinning, malicious filenames and disabled-token permissions.
- [ ] Resolve no-step private Actions failure (issue #1); actual root cause unknown.
- [ ] Build opt-in GitHub App PR comments and duplicate-finding suppression; host authorization and secrets policy needed.
- [ ] Prove higher usefulness/accuracy against CodeRabbit via controlled benchmarks before public performance claims.

See [integration guide](PUSH_AND_PR.md).

## Evidence checkpoint — 18 November 2026 (updates earlier draft statuses)

Historical unchecked items above were written before newer verification and
must not override this checkpoint. Source remains **private and unreleased**.

- [x] Windows Python 3.12.10 full tests: 127 discovered on draft PR #10,
  **126 passed, 1 skipped** (Windows symlink limitation). Draft PR #11
  extends this to 135 discovered, **134 passed, 1 skipped** in its local
  preflight checkout. Both used disposable Git fixtures.
- [x] Native Codex 0.166.0 successfully invoked the read-only reviewer MCP.
- [x] A synthetic Codex + reviewer + Orbit Core v0.31.0 dual-MCP session
  previewed and read back an IN_PROGRESS checkpoint; the reviewer itself
  did not mutate Orbit state or accept a review.
- [x] Source distribution and wheel built in isolated Windows packaging QA;
  a fresh virtual environment installed the wheel and successfully called
  the CLI. Generated development artifacts were **not published**.
- [x] Private draft PR #11 adds safe Git stderr/policy errors, eight
  regression/preflight checks, security/privacy documentation and an explicit
  release-authority gate.
- [ ] Hosted Actions CI green: newest private-reviewer runs still have
  runner_id=0 and zero executed steps. In contrast, public Orbit Core
  GitHub Actions runners succeeded. Specific cause remains unverified.
- [ ] Owner-selected licensing/product distribution; private security
  reporting; cross-host and Linux/macOS tests; real model and vendor
  accuracy runs; GitHub PR provider permissions; pilot/user feedback.
- [ ] Competitor parity, automated repair/verification, support SLA
  and public release: **NOT ESTABLISHED**.

Read [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) for go/no-go requirements
and `python tools/release_preflight.py` for a local metadata audit.

## Host-authored findings validation — development milestone (2026-11-18)

Draft development now exposes a read-only, agent-neutral evidence intake for
host-supplied review hypotheses. It checks immutable base/head SHAs and diff
SHA-256, only retains findings at real added-line positions (or criteria-linked
omission evidence), and never upgrades them to verified defects, approved
fixes or merge authorization. No model is invoked by this new tool. This is
not CodeRabbit-parity or a measured AI reviewer accuracy gain. Refer to
[AGENT_REVIEW_EVIDENCE.md](AGENT_REVIEW_EVIDENCE.md) and the stacked draft PR.


## Latest engineering checkpoint — 25 November 2026

- [x] PR #10's unique Unicode source-line delimiter hardening was cherry-picked into PR #12 as f80782d; it is no longer missing from the top feature line.
- [x] Ollama redirect HTTPError response cleanup landed in 70b25f3; redirects remain denied and the response body is closed.
- [x] Git command output is streamed into a bounded temporary file; oversized producers are terminated before the byte cap is exceeded.
- [x] Windows Python 3.11.15, 3.12.10 and 3.14.5 full suites each report 152 run, 151 passed, 1 symlink-permission skip, 0 failures; all three were run with ResourceWarning treated as an error.
- [x] SEC001 now shares known GitHub fine-grained/legacy and OpenAI `sk-` token patterns with the AI-input safety gate; source text is withheld and regression-tested. This is not comprehensive secret scanning.
- [x] MCP stdio converts a nested-JSON parser RecursionError into a bounded parse error and continues serving subsequent requests; regression tested across Python 3.11/3.12/3.14.
- [x] Policy, CI-triage and saved-review JSON loaders now sanitize recursion-depth failures rather than exposing CLI tracebacks.
- [ ] Hosted Actions run #45565669782 for current head 3d26a08 failed before runner assignment (runner_id=0, zero steps); owner billing/spending inspection and a real rerun are required.
- [ ] Native Claude/Antigravity acceptance, Linux/macOS matrix, real-model accuracy benchmark, independent security/privacy review and owner license/version decisions remain open.
