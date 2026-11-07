# Independent AI Code Reviewer (working title)

**Status: research and validation setup only.** This repository does not yet ship an AI reviewer, run model requests, or claim that it beats existing tools. The GitHub repository currently has a leading hyphen in its slug; this display title is intentionally neutral until the owner renames it.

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
- [Ten pinned public PR fixtures](benchmarks/cases.json)
- [Reviewer-output schema](benchmarks/evaluation/result.schema.json)
- [Result-storage policy](benchmarks/results/README.md)

Long-form research and decision memory remain in [Notion](https://app.notion.com/p/4114f681d4888170856ec07c7524e88c); the [validation study](https://app.notion.com/p/4114f681d488812493a0c93a83150487) is the experiment record. **GitHub is the source of truth for code and versioned benchmark inputs; Notion for product research and decisions.**

## Validate fixture metadata (Python 3.11+, standard library only)

```bash
python tools/validate_fixtures.py
python -m unittest discover -s tests -v
```

These checks **do not download or execute third-party code**. They only validate curated metadata and its format. GitHub Actions repeats the same checks.

## Project status

| Item | Status |
| --- | --- |
| Competitor research | Documented; validation hypotheses open |
| Ten real PR snapshots | Pinned and machine-checkable |
| Same-snapshot CodeRabbit/Codex/Claude runs | **NOT RUN** |
| Independent reviewer implementation | **NOT STARTED** |
| Performance or cost claims | **NONE** |

## Safety principles

Review external pull requests as *untrusted input*. Never run external checkout scripts or tests on the host without an explicit isolated sandbox, time/resource limits and authorization. No automatic installation, code modification, PR posting, merge or model-provider upload without suitable permissions. Do not paste raw proprietary code into reports.

## Related products

Orbit Core may **optionally** supply project instructions and receive reviewer results later; it is not required to use this product. Development agents are not the independent reviewer. Do not write this product's implementation into Orbit Core.

No license has been chosen yet; the repository is private by default. No licensing grant is implied.
