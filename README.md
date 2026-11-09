# Independent AI Code Reviewer (working title)

**Status: v0.1 development prototype.** A read-only local static review engine is implemented on the development branch. The reviewer now includes a provider-neutral experiment and an optional Ollama loopback adapter. That adapter has been tested with fake model responses only, not against a real installed model. Nothing here claims semantic review accuracy or superiority over existing tools. The GitHub repository currently has a leading hyphen in its slug; this display title is intentionally neutral until the owner renames it.

## Why this exists

AI-assisted coding can produce large diffs faster than humans can verify them. We are testing the hypothesis that an **independent second opinion with inspectable evidence, task-intent checks, and explicit uncertainty** helps developers find important regressions with fewer distracting comments.

Competing tools already offer strong review functionality. We will benchmark against **CodeRabbit, Codex, and Claude** before deciding the product's exact wedge or building a hosted service.

## What's in this repository

- [Vision and product boundaries](docs/VISION.md)
- [Market research and source references](docs/RESEARCH.md)
- [Proposed architecture](docs/ARCHITECTURE.md)
- [Validation and development roadmap](docs/ROADMAP.md)
- [Experiment protocol](docs/EVALUATION.md)
- [Orbit planning handoff](docs/ORBIT_HANDOFF.md)
- [Local reviewer development guide](docs/DEVELOPMENT.md)
- [Opt-in pre-push and GitHub PR checks](docs/PUSH_AND_PR.md)
- [Codex, Claude Code, Antigravity and optional Orbit integration](integrations/README.md)
- [Portable AI code-review skill](skills/ai-code-review/SKILL.md)
- [EGM-inspired independent review experiment](docs/EGM_EXPERIMENT.md)
- [Ten pinned public PR fixtures](benchmarks/cases.json)
- [Reviewer-output schema](benchmarks/evaluation/result.schema.json)
- [Result-storage policy](benchmarks/results/README.md)

Long-form research and decision memory remain in [Notion](https://app.notion.com/p/4114f681d4888170856ec07c7524e88c); the [validation study](https://app.notion.com/p/4114f681d488812493a0c93a83150487) is the experiment record. **GitHub is the source of truth for code and versioned benchmark inputs; Notion for product research and decisions.**

## Validate fixture metadata (Python 3.11+, standard library only)

```bash
python tools/validate_fixtures.py
python -m unittest discover -s tests -v
```

The validators and tests do not download or execute external repository code. Tests create disposable local Git projects. GitHub Actions is configured to repeat them, but the initial runner failed before showing any steps; a green CI run has not yet been verified.

## Local prototype (Python 3.11+ and Git)

```bash
python -m reviewer review --repo /path/to/repo --base HEAD~1 --head HEAD --format json
python -m reviewer review --repo /path/to/repo --base main --head feature --policy task-policy.example.json
```

The reviewer checks added lines for a small number of risky patterns (possible credentials, Python `shell=True`, Python `verify=False`) and optionally checks explicit changed-file scope. It emits structured evidence pointers but **does not verify task acceptance criteria, run project code, or call a hosted AI service**. `--fail-on high` makes it possible to fail a CI check on high-severity findings. See [development status and limitations](docs/DEVELOPMENT.md).

## Offline AI experiment planning (no network)

```bash
python -m reviewer plan-ai --repo /path/to/repo --base HEAD~1 --head HEAD --mode paired --policy task-policy.example.json
```

This generates source-free metadata for two reviewer roles (contextual and independent), without executing any AI model or transmitting code. An injected backend interface and mock-provider tests exist in `reviewer/experiment.py`, and an explicit-consent local Ollama adapter is included; no cloud-provider or real Ollama session has been executed. The model-output parser validates added-line citations, rejects fabricated locations and labels findings **unverified**. See [design and safety gates](docs/EGM_EXPERIMENT.md).

## Optional Ollama review (requires user confirmation)

With Ollama installed, running, and a trusted locally served model selected, the intended CLI is:

```bash
python -m reviewer ai-review-local --repo /path/to/repo --base HEAD~1 --head HEAD --model gemma4 --mode single --confirm-share-with-local-model
```

`--mode paired` sends the same pinned diff to **two separate stateless local model requests**, not two proven native subagents. The command always requires `--confirm-share-with-local-model` and sends code only to fixed loopback `127.0.0.1:11434` (no redirects or proxy). Check whether the selected Ollama model **itself** uses remote/cloud infrastructure; localhost is not a guarantee of private inference. The adapter has **mock transport tests only** so far. It does not run repository code, post PR comments, merge, or edit files. Its outputs are hypotheses, not verified bugs. Read [EGM experiment and safety gates](docs/EGM_EXPERIMENT.md).

## Coding-agent integration (new experimental branch)

The same standalone reviewer now has a **read-only stdio MCP adapter** (`python -m reviewer.mcp_server`) for Codex, Claude Code, Antigravity and other compatible MCP clients. It exposes three project-scoped tools: `code_review_static`, `code_review_plan_ai`, and `code_review_orbit_gate`. Orbit is **optional**; the last tool only prepares evidence and never writes to Orbit's ledger or approves code.

The review server requires an explicitly configured `AICODE_REVIEW_ROOT` and refuses all requests for paths outside that directory. It **does not expose model-upload or command-execution tools**. A user-approved, separate local Ollama CLI remains available.

Install and configure only after reviewing the source: [Host setup and limitations](integrations/README.md). No native coding-agent or Orbit host connection has yet been verified.

## v0.2 development slice — review before commit, repair and CI diagnosis

The new [repair and CI design](docs/REPAIR_AND_CI.md) adds:
- `review-worktree` (staged, unstaged, combined tracked changes; untracked files are listed as **not reviewed**);
- `fix-plan` (bounded, unapproved coding-agent repair tasks);
- `fix-recheck` (known static-rule presence in a later descendant commit, **not** proof of a verified repair);
- `ci-triage` (read-only CI evidence classifier, including failure before job steps).

They are also available as four additional **read-only MCP tools**; the coding agent must use its own approved editing/test tools to repair a bug. No autonomous code repair or CI workflow rerun is built. See [market validation gates](docs/MARKET_VALIDATION.md) before any superiority or commercial claim.

```sh
ai-code-reviewer review-worktree --repo /path/to/project --scope all
ai-code-reviewer ci-triage --input /private/ci-record.json
ai-code-reviewer fix-plan --review /private/review.json
ai-code-reviewer fix-recheck --repo /path/to/project --review /private/review.json --new-head FIX_SHA
```

## Opt-in Git push and pull-request gates

The development branch now includes `pre-push-check` for reviewing the exact commits supplied by Git's pre-push hook, and `pr-check` for sanitized GitHub step summaries and workflow annotations. The Git hook and [read-only PR workflow example](integrations/github/pr-review.yml.example) are **examples only** and are **not installed or enabled**.

See [setup, limitations, and real-host validation gates](docs/PUSH_AND_PR.md). Both modes use limited static heuristics; neither represents independently verified bugs, a full AI PR review, or a successful CI release.

## Project status

| Item | Status |
| --- | --- |
| Competitor research | Documented; validation hypotheses open |
| Ten real PR snapshots | Pinned and machine-checkable |
| Same-snapshot CodeRabbit/Codex/Claude runs | **NOT RUN** |
| Local read-only static reviewer | **Development branch; 13 local prototype tests in initial workspace PASS** |
| Independent-review experiment interface | **Implemented with mock-provider tests only; 14 new experiment tests passed locally** |
| Optional local Ollama adapter | **Code, fake-server loopback tests; actual Ollama model NOT VERIFIED** |
| Hosted AI provider integration | **NOT IMPLEMENTED** |
| Live reviewer accuracy | **NOT MEASURED** |
| Cross-agent MCP + optional Orbit evidence tool | **Development branch only; host acceptance NOT RUN** |
| CI triage and fix task/recheck | **Read-only development prototype; no code edits, agent execution or CI rerun** |
| Staged/unstaged review | **Tracked changes only; untracked files explicitly excluded** |
| Performance or cost claims | **NONE** |

## Safety principles

Review external pull requests as *untrusted input*. Never run external checkout scripts or tests on the host without an explicit isolated sandbox, time/resource limits and authorization. No automatic installation, code modification, PR posting, merge or model-provider upload without suitable permissions. Do not paste raw proprietary code into reports.

## Related products

Orbit Core may **optionally** supply project instructions and receive reviewer results later; it is not required to use this product. Development agents are not the independent reviewer. Do not write this product's implementation into Orbit Core.

No license has been chosen yet; the repository is private by default. No licensing grant is implied.
