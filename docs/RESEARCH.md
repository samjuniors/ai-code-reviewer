# Market research — index and preliminary findings

## Engineering workflow reference · 2026-11-13

See the [pinned mattpocock/skills snapshot](https://github.com/mattpocock/skills/commit/5863806dd4e15c63174bee4e7515a4256792ecfa) and its [MIT notice](https://github.com/mattpocock/skills/blob/5863806dd4e15c63174bee4e7515a4256792ecfa/LICENSE). The two-source review and symptom-check evidence patterns inform independently written changes. The reviewer uses its existing explicit policy, model sessions, Git comparisons and read-only recheck. The collection and its prompt or script files are not bundled. See the [Notion research record](https://app.notion.com/p/4114f681d4888170856ec07c7524e88c).

The optional task policy accepts up to 20 standards and 20 criteria in the
semantic review, with 4,000 combined characters. Each `standards` entry is a
documented rule supplied with its source location. `acceptance_criteria`
contains the approved behavior. The model can cite the supplied `S1` or
`C1` IDs (one-based within each list). Its report labels the evidence basis,
keeps general findings available and reports missing sources explicitly.
Criterion omissions can be proposed without an added diff line. All
semantic findings remain unverified hypotheses. Static review, optional model
consent and standalone use remain available. See [behavior evidence](REPAIR_AND_CI.md#caller-reported-behavior-evidence) for fix rechecks.

Research date: **2026-11-07**. Vendor features and prices may change. This file summarizes hypotheses; [Notion research](https://app.notion.com/p/4114f681d4888170856ec07c7524e88c) contains the broader sourced comparison.

## Competitors and source links
| Tool | Relevance | Source |
| --- | --- | --- |
| CodeRabbit | Mature PR/CLI reviewer, fixes, rules, integrations | https://www.coderabbit.ai/pricing |
| Qodo | Code review and team governance | https://www.qodo.ai/pricing/ |
| Cursor Bugbot | AI PR bug detection in Cursor workflows | https://cursor.com/docs/bugbot |
| Greptile | Deep codebase-context reviews | https://www.greptile.com/blog/greptile-v4 |
| GitHub Copilot code review | Native GitHub review | https://docs.github.com/en/copilot/how-tos/use-copilot-agents/use-code-review |
| OpenAI Codex | Local and GitHub reviews | https://learn.chatgpt.com/docs/code-review |
| Claude Code Review | Managed code review with specialist agents | https://support.claude.com/en/articles/14233555-set-up-code-review-for-claude-code |
| Graphite | Stacked PR workflows and AI review | https://graphite.com/pricing |
| PR-Agent | Open-source, configurable PR reviewer | https://github.com/The-PR-Agent/pr-agent |
| SonarQube | Static analysis and quality gates | https://docs.sonarsource.com/sonarqube-server/2026.1/project-administration/ai-features/enable-ai-codefix |

**Names:** Qoder is primarily an AI coding environment, different from Qodo. The CodeMonkey name appears on multiple tools; do not treat it as a direct CodeRabbit competitor without an exact product URL. "Codex Rabbit" may mean CodeRabbit, but is not verified as a distinct vendor.

## Observed competitive saturation
The following are **not** unique: a diff review, inline comments, custom rules, repository context, BYOK, an automated PR bot, multi-agent review or generic suggested fixes. Claim no moat for them without evidence.

## Candidate gaps to test
- **Task-intent verification:** show how a change diverges from the requested acceptance criteria or approved scope.
- **Inspectably supported findings:** reference a code path, a reproduced test, or explicitly mark the issue unverified.
- **Fix-recheck:** independently evaluate whether a supposed fix resolves the original issue without regressions.
- **Transparent data and review cost:** explicit context and per-run budget caps.

**No evidence yet that our proposed implementation does these better than incumbents.**

## Independent benchmarks
- GitHub ReviewBench: https://github.com/review-bench/ReviewBench
- ReviewBench method: https://github.com/review-bench/ReviewBench/blob/main/docs/METHODOLOGY.md
- Public test set: https://github.com/review-bench/ReviewBench/tree/main/corpus/test
- Vendor-run Entelligence comparison: https://www.entelligence.ai/code-review-benchmark-2026

Do not mix published benchmark numbers from different scoring systems. Do not use ReviewBench golden findings as model input. Additional blind human reviews and clean-change controls are necessary.


## External reviewer architecture reference — Google Elephant-Goldfish Model (2026-11-09)

**[Official Google-hosted repository](https://github.com/google/elephant-goldfish-model)** · [architecture](https://github.com/google/elephant-goldfish-model/blob/main/docs/designs/architecture.md) · [harness limits](https://github.com/google/elephant-goldfish-model/blob/main/docs/harnesses.md) · [test evidence](https://github.com/google/elephant-goldfish-model/blob/main/TESTING.md) · Apache-2.0. The repository says it is **not an officially supported Google product**.

EGM is primarily a **software design/specification review plugin**, not a direct AI PR code-review competitor. It separates a deep-context **Elephant** author/resolver from fresh-context **Goldfish** reviewer subagents, using independent rubrics and human adjudication. Its skills cover brainstorm, draft, review, configurable review loop, resolution, documentation bootstrap and code-vs-specification drift reporting.

**Candidate product lessons:** isolate the code reviewer from the implementation agent's persuasive prior conversation; supply the actual diff, task requirements and source references; tag evidence and uncertainty; track a missing/failed review as NOT_RUN; compare single vs multi-reviewer cost, noise and bug detection. Host instruction files may still be inherited by fresh subagents, so test actual isolation instead of claiming a blank context. EGM's design write boundaries are partly conventions rather than enforced security controls.

**Decision:** researched reference only. Do not install, copy source, add as dependency, make EGM/O​rbit mandatory, or claim validation until separately reviewed and approved. The detailed evaluation and a proposed head-to-head experiment are recorded in the [Notion product research](https://app.notion.com/p/4114f681d4888170856ec07c7524e88c). No local reviewer engine changes result from this research.
