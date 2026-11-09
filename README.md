# Independent AI Code Reviewer (working title)

**Status: v0.1 development prototype.** A read-only local static review engine is implemented on the development branch. It does not call AI models, produce semantic reviews, or claim superiority over existing tools. The GitHub repository currently has a leading hyphen in its slug; this display title is intentionally neutral until the owner renames it.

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

## Project status

| Item | Status |
| --- | --- |
| Competitor research | Documented; validation hypotheses open |
| Ten real PR snapshots | Pinned and machine-checkable |
| Same-snapshot CodeRabbit/Codex/Claude runs | **NOT RUN** |
| Local read-only static reviewer | **Development branch; 13 local prototype tests in initial workspace PASS** |
| Semantic AI reviewer | **NOT STARTED** |
| Performance or cost claims | **NONE** |

## Safety principles

Review external pull requests as *untrusted input*. Never run external checkout scripts or tests on the host without an explicit isolated sandbox, time/resource limits and authorization. No automatic installation, code modification, PR posting, merge or model-provider upload without suitable permissions. Do not paste raw proprietary code into reports.

## Related products

Orbit Core may **optionally** supply project instructions and receive reviewer results later; it is not required to use this product. Development agents are not the independent reviewer. Do not write this product's implementation into Orbit Core.

No license has been chosen yet; the repository is private by default. No licensing grant is implied.
