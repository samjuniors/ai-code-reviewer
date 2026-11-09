# Development checkpoint — v0.1 local reviewer

**Branch:** dev/v0.1.0-local-reviewer. Keep separate from main pending review; do not merge without acceptance.

## Implemented

- Local CLI reviews committed Git changes by exact resolved base/head commit SHA.
- Static checks flag likely credential/private-key material, Python shell=True and verify=False; these are heuristic warnings, **not confirmed vulnerabilities**.
- Optional task policy checks explicitly forbidden and expected changed-file patterns. Acceptance criteria are displayed **unverified**.
- JSON and Markdown output with line numbers where applicable, severity, diff hash, and no raw matched source text.
- Fully read-only by design: no code from the reviewed repository is run, no provider is called, no changes are made by the reviewer.
- Unit tests use disposable local Git fixtures. They do not download or run arbitrary third-party code.
- `reviewer/experiment.py` now contains opt-in, provider-neutral single/paired reviewer sessions, bounded Git inputs, external-code-upload denial by default, anchored JSON findings and fail-closed parsing. There is **no live model backend** and no claim of verified native child-agent isolation.

## Run

Use Python 3.11+ and Git from an ordinary checkout of this repository.

    python -m reviewer review --repo . --base HEAD~1 --head HEAD --format json
    python -m reviewer review --repo /path/to/project --base main --head feature --policy task-policy.example.json
    python -m unittest discover -s tests -v
    python tools/validate_fixtures.py
    python -m reviewer plan-ai --repo . --base HEAD~1 --head HEAD --mode paired --policy task-policy.example.json

Exit codes: 0 = review completed; 2 = input/Git/policy error; 3 = triggered --fail-on severity threshold. Default is no gating. No findings does **not** imply code is safe.

## Limitations

This is an offline **static reviewer plus mock-tested independent-review protocol**, not yet a live LLM reviewer. No real cross-file reasoning, independent reproduction/test execution, semantic task verification, native agent isolation, model-provider adapter or verified fix closure exists yet. Only added lines are scanned by these three rules. Very large diffs are rejected; uncommitted edits are ignored. The production stack and release status remain undecided.

## Next development slice

1. Implement an actual provider adapter only after explicit code-upload permission, network destination restriction, cost/time/token caps and data handling have been reviewed. The protocol and 14 offline stub tests are complete.
2. Extend source-backed validation beyond added lines and test the isolation claims on real host agents; current outputs remain hypotheses with basic redaction.
3. Evaluate blinded against CodeRabbit, Codex and Claude on identical pinned ReviewBench fixtures.
4. Implement human-approved fix verification after real evidence exists.

## Experimental checkpoint — 2026-11-09

See [EGM independent review experiment](EGM_EXPERIMENT.md). Fourteen new offline tests passed on a local replica of the relevant existing Git components and policy types. The full GitHub branch suite and external model behavior have **not** been verified. No model was contacted and no API key was used.

## CI and gates

The private repo's initial GitHub Actions run failed with no job steps shown. Local test PASS is **not** GitHub-hosted CI PASS. See GitHub issue #1. Do not claim a stable release or merge until CI and owner review are complete.

## Orbit boundary

Orbit may coordinate planning, tasks and handoff once a real Orbit runtime is available. Its runtime has not been invoked to implement or execute this branch. This is a standalone product with its own GitHub history.
