# Development checkpoint — v0.1 local reviewer

**Branch:** dev/v0.1.0-local-reviewer. Keep separate from main pending review; do not merge without acceptance.

## Implemented

- Local CLI reviews committed Git changes by exact resolved base/head commit SHA.
- Static checks flag likely credential/private-key material, Python shell=True and verify=False; these are heuristic warnings, **not confirmed vulnerabilities**.
- Optional task policy checks explicitly forbidden and expected changed-file patterns. Acceptance criteria are displayed **unverified**.
- JSON and Markdown output with line numbers where applicable, severity, diff hash, and no raw matched source text.
- Fully read-only by design: no code from the reviewed repository is run, no provider is called, no changes are made by the reviewer.
- Unit tests use disposable local Git fixtures. They do not download or run arbitrary third-party code.

## Run

Use Python 3.11+ and Git from an ordinary checkout of this repository.

    python -m reviewer review --repo . --base HEAD~1 --head HEAD --format json
    python -m reviewer review --repo /path/to/project --base main --head feature --policy task-policy.example.json
    python -m unittest discover -s tests -v
    python tools/validate_fixtures.py

Exit codes: 0 = review completed; 2 = input/Git/policy error; 3 = triggered --fail-on severity threshold. Default is no gating. No findings does **not** imply code is safe.

## Limitations

This is an offline **static prototype**, not an LLM reviewer. No cross-file reasoning, independent repro/test execution, semantic task verification, agent review or verified fix closure exists yet. Only added lines are scanned by these three rules. Very large diffs are rejected; uncommitted edits are ignored. The production stack and release status remain undecided.

## Next development slice

1. Choose first model adapter and implement explicit permission for sending repository code to a provider; bound data, network, cost and time. Mock it in tests without credentials.
2. Add structured findings with source-attested line references and prevent model-generated secrets from reaching reports.
3. Evaluate blinded against CodeRabbit, Codex and Claude on identical pinned ReviewBench fixtures.
4. Implement human-approved fix verification after real evidence exists.

## CI and gates

The private repo's initial GitHub Actions run failed with no job steps shown. Local test PASS is **not** GitHub-hosted CI PASS. See GitHub issue #1. Do not claim a stable release or merge until CI and owner review are complete.

## Orbit boundary

Orbit may coordinate planning, tasks and handoff once a real Orbit runtime is available. Its runtime has not been invoked to implement or execute this branch. This is a standalone product with its own GitHub history.
