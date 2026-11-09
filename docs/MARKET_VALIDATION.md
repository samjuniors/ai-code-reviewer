# Commercial readiness and CodeRabbit competitive baseline (2026-11-09)

**We do NOT claim to be better than CodeRabbit today.** This is a
source-backed competitive hypothesis and a plan to earn a measurable claim.

## Competition — capabilities already in the market

From [CodeRabbit's official review product page](https://www.coderabbit.ai/review)
and [public code-review skill](https://github.com/coderabbitai/skills/blob/main/skills/code-review/SKILL.md):

- CLI and IDE review before commit, including committed and uncommitted scopes.
- Git-provider PR review and line-by-line comments.
- Multi-model independent review, repository context and verification agents.
- Fix suggestions and agent-assisted fix/review cycles.
- Pre-merge checks, automated cleanup, post-merge action hooks.

**These are not unique selling points.** Competitors including Qodo,
Copilot, Claude and Greptile must be rechecked before pricing/positioning.

## Our differentiators — experiments, not promises

1. **Evidence-linked remediation:** A bug is not marked fixed just because
   a new change removes a reported pattern. Separate an independently
   reproduced behavior fix from a static heuristic that no longer triggers.
2. **Failure-aware CI recovery:** Classify unavailable runners, permissions,
   workflow problems, dependency failures and test failures based on actual
   evidence. Do not waste developer tokens editing application code when
   GitHub failed before scheduling any steps.
3. **Agent-neutral local-first deployment:** Same locally scoped MCP/CLI
   review across Codex, Claude Code, Antigravity, with Orbit optional.
4. **Auditable task-intent coverage:** Explicit requirement-to-code mappings
   with source-backed findings and practical test evidence. **Not implemented.**
5. **Measure noise and repair outcomes:** False-positive comments per PR,
   serious-miss rate, useful fixes, verified recheck rate, time and cost.

## Benchmark plan

[GitHub ReviewBench](https://github.com/review-bench/ReviewBench) provides
219 public PRs spanning 19 languages, expert-audited findings and standardized
scoring. Our current repository contains 10 pilot pinned PR cases from the
public test corpus, but we have **NOT** run them against this reviewer or
CodeRabbit. Do not conflate different vendor benchmarks.

Required experiment design:
- Pin identical base and head commits, task context, and reviewer versions.
- Evaluate baseline CodeRabbit and at least two other tools on identical
  inputs, plus our single reviewer and independent paired mode.
- Add negative/clean-change controls to measure hallucinated comments.
- Blind-score precision, recall, high-severity misses, false positives/PR,
  verified remediation closure, latency, human time and total model cost.
- Publish exact methodology, limitations and reviewer configurations.
- Only say "more accurate" or "better" for the precisely defined
  metric, version, dataset and reproducible results.

ReviewBench's published metrics and other vendor-sponsored comparisons are
not interchangeable. See [GitHub ReviewBench introduction](https://github.blog/ai-and-ml/reviewbench-an-open-benchmark-for-ai-code-review/).

## Launch gates

- [ ] Hosted CI green, peer code/security review, real-host MCP acceptance.
- [ ] User-controlled auth, telemetry, secrets and data retention policy.
- [ ] PR integration with least-privilege permissions and comment deduplication.
- [ ] Verified fix/recheck with reproducible tests (not just pattern absence).
- [ ] Safe unattended-mode policy, bounded retries and audited write actions.
- [ ] Free/trial/commercial pricing and clearly stated model-cost responsibility.
- [ ] Independent benchmark evidence and qualitative pilot feedback.
- [ ] License, security disclosure policy, terms/privacy and support processes.
- [ ] Release package signatures/checksums and upgrade/rollback tests.

**Current status:** Standalone research/development prototype with static
review, offline experiment scaffolding, local Ollama adapter, optional Orbit
handoff and read-only CI/fix guidance. Not production or market ready.

## v0.3 checkpoint — pre-push and PR integration samples

A candidate Git hook and least-privilege GitHub Actions workflow are now authored (see [setup](PUSH_AND_PR.md)). They use static checks only; PR reports contain bounded sanitized annotations and no code model/API calls. Neither example has been installed or live-host verified. Their existence is **feature coverage only**, not an accuracy, detection quality or performance claim.

The product still lacks actual autonomous repair, evidence-backed semantic review, deduplicated PR comments, commercial licensing, approved CI and comparable independent benchmark results. Do not advertise as equivalent or superior to CodeRabbit until these gates are demonstrated.
