# Samjuniors AI Code Reviewer

> **Agent continuity (2026-12-30):** Start at [AGENTS.md](AGENTS.md), [Claude Code instructions](CLAUDE.md), and the [cross-agent handoff](docs/HANDOFF.md). The [dated machine-readable checkpoint](docs/HANDOFF_STATE.json) captures actual branch references, tests, blockers and next work.

**Independent, local-first code review for coding agents. Orbit is optional.**

> **Status: private pre-release development (`0.1.0.dev0`) — NOT PUBLIC,
> NOT PRODUCTION READY.** Static checks, external analyzer wrappers, two-stage
> BYOK AI review (`ai-review`), and GitHub PR publishing (`pr-publish`, dry-run
> default) are implemented and tested offline/with fake transports. Live LLM
> quality benchmarks, interactive Claude Code sessions, and live GitHub PR
> publishing have **not** been executed yet. Do not treat no findings as approval.

## Why we're building it

Rapid AI-assisted coding needs a second review that ties warnings to exact
commits and makes uncertainty visible. The design focuses on evidence-linked
repair plans, conservative CI diagnosis and agent-neutral use. These are
**hypotheses to benchmark**, not claims of better detection than CodeRabbit,
Codex, Claude or other reviewers.

## Current capabilities

| Capability | State |
| --- | --- |
| Read-only committed Git diff review | Implemented; small heuristic rule set |
| Before-commit staged/unstaged tracked changes | Implemented; untracked contents excluded |
| Possible credentials, Python `shell=True`, insecure TLS patterns | Limited static detection only |
| Task-scoped forbidden/expected path policy | Implemented; no semantic acceptance verification |
| Offline paired AI-review planning | Implemented; no model calls |
| Local Ollama AI experiment (`ai-review-local`) | Explicit-consent, mock/loopback tested; real model unverified |
| Two-stage BYOK AI review (`ai-review`: Finder → Verifier → Grounder) | Implemented (`anthropic`, `openai-compat`, `ollama`); offline fake-transport tested only |
| Opt-in external static analyzers (`analyze` / `--analyzers`) | Implemented (`ruff`, `mypy`, `bandit`, `semgrep`, `gitleaks`, `eslint`, `tsc`, `go_vet`); zero installs, explicit trust/config gates |
| Read-only MCP server, 8 tools | Implemented; native Windows Codex invocation verified (2026-11-18) |
| Claude Code plugin bundle (`integrations/claude/plugin/`) | Manifest/agents/skills/`/ai-code-reviewer:review`; `claude plugin validate --strict` passed; live session NOT RUN |
| Host-authored semantic findings location validation | Implemented; verifies added-line grounding, NOT defect correctness |
| Optional Orbit checkpoint handoff | Synthetic Windows Codex + Orbit Core v0.31.0 verified |
| Fix-plan, caller-reported recheck, CI diagnosis | Implemented; no autonomous edits or test execution |
| Opt-in pre-push / PR check examples | Implemented as examples; not installed or enabled |
| Sticky PR summary + deduplicated inline comments (`pr-publish`) | Implemented (dry-run default, `COMMENT`-only); loopback/offline tested, live PR NOT RUN |
| Scored competitor benchmarks and public release | Not completed (`BLOCKED` on owner license/version and live benchmarks) |

## Requirements and basic use

Python **3.11+** and Git. The reviewer has no runtime PyPI dependencies.
To experiment safely, use a reviewed commit in an isolated checkout; there
is no published release or licensed distribution package yet.

```sh
# Read committed changes; results are unverified static observations.
python -m reviewer review --repo /path/to/project --base BASE_SHA --head HEAD_SHA --format json

# Read tracked staged edits during coding.
python -m reviewer review-worktree --repo /path/to/project --scope staged

# Opt-in installed external analyzers (no AI calls; never installs tools).
python -m reviewer analyze --repo /path/to/project --scope worktree --analyzers ruff,bandit,gitleaks

# Metadata-only AI review dry-run (no model call, no source upload).
python -m reviewer ai-review --repo /path/to/project --scope worktree --provider anthropic --model claude-sonnet-4-5 --plan

# Dry-run GitHub PR sticky summary + deduplicated inline comments (requires --publish + GITHUB_TOKEN to post).
python -m reviewer pr-publish --review /private/review.json --repo owner/name --pr 123

# Offline experiment plan and fix/CI helpers (no model request or code edits).
python -m reviewer plan-ai --repo /path/to/project --base BASE_SHA --head HEAD_SHA --mode paired
python -m reviewer fix-plan --review /private/review.json
python -m reviewer fix-recheck --repo /path/to/project --review /private/review.json --new-head FIX_SHA
python -m reviewer ci-triage --input /private/ci-record.json
```

The reviewer can return an exit code **3** for a configured high-severity
static gate, but exit code **0** does **not** prove code correct, secure or
tested. Keep review reports out of public logs when filenames or metadata
may be confidential.

### Portable coding-agent MCP

Configure an explicitly bounded project root and launch the stdio server
with an interpreter that can import the reviewer module:

```sh
# POSIX example; set the environment variable in PowerShell on Windows.
AICODE_REVIEW_ROOT=/ABS/PATH/PROJECT python -m reviewer.mcp_server
```

The MCP adapter exposes eight **read-only** tools:
`code_review_static`, `code_review_worktree`, `code_review_plan_ai`,
`code_review_orbit_gate`, `code_review_fix_plan`,
`code_review_fix_recheck`, `code_review_ci_triage`, `code_review_validate_agent_findings`.

See [Codex, Claude Code, Antigravity and Orbit setup](integrations/README.md).
Orbit is independent and optional. A Codex model session and a synthetic
Orbit handoff passed on Windows; **Claude Code and Antigravity native
acceptance remain pending**.

### Optional local AI experiment

An explicitly authorized Ollama test can send a bounded source diff to a
locally bound endpoint:

```sh
python -m reviewer ai-review-local --repo /path/to/project --base BASE_SHA --head HEAD_SHA --model TRUSTED_LOCAL_MODEL --confirm-share-with-local-model
```

**This shares source with the configured model.** A loopback Ollama
connection does not guarantee inference is offline; do not use an unverified
model on proprietary or regulated code. Outputs are hypotheses, not verified
defects.

## Verification and privacy

The offline unit suite covers deterministic static checks, MCP stdio boundaries,
two-stage BYOK review (fake transports), external analyzer wrappers, and dry-run/loopback
PR publishing across Python 3.11, 3.12, and 3.14; see [VERIFICATION.md](docs/VERIFICATION.md)
for exact commit-scoped counts and Windows symlink/POSIX path skips.
Benchmark metadata validation (10 pinned fixtures) is **not** an accuracy score.

```sh
python tools/validate_fixtures.py
python -m unittest discover -s tests -v
python tools/release_preflight.py
```

Read [Security](SECURITY.md), [privacy and data flows](docs/PRIVACY.md) and
[release blockers](docs/RELEASE_CHECKLIST.md) before connecting a model or
using this with an untrusted project.

The private source has **no selected public license**. No rights to
redistribute or reuse the source are implied. The owner must choose license,
contact/support and publication policy before making it public.

## Source documentation

[Architecture](docs/ARCHITECTURE.md) ·
[Development](docs/DEVELOPMENT.md) ·
[Research](docs/RESEARCH.md) ·
[Evaluation](docs/EVALUATION.md) ·
[Repair and CI](docs/REPAIR_AND_CI.md) ·
[Agent findings evidence](docs/AGENT_REVIEW_EVIDENCE.md) ·
[Actions runner recovery](docs/ACTIONS_RUNNER_RECOVERY.md) ·
[Opt-in GitHub/PR gate](docs/PUSH_AND_PR.md) ·
[Benchmark limitations](docs/MARKET_VALIDATION.md).

**Source repository:** https://github.com/samjuniors/-ai-code-reviewer
(the leading hyphen is part of the current private repository name).
