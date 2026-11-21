# Development checkpoint — v0.1 local reviewer

> **Historical v0.1 checkpoint.** This document describes an earlier development phase, not the current code head. For current draft PR #12, independent agent review evidence, GitHub Actions billing blockage and what to do next, read [the latest handoff](HANDOFF.md), [verification matrix](VERIFICATION.md) and [dated state](HANDOFF_STATE.json). Do not interpret below's older NOT_RUN flags as overriding later verified synthetic tests.

**Branch:** dev/v0.1.0-local-reviewer. Keep separate from main pending review; do not merge without acceptance.

## Implemented

- Local CLI reviews committed Git changes by exact resolved base/head commit SHA.
- Static checks flag likely credential/private-key material, Python shell=True and verify=False; these are heuristic warnings, **not confirmed vulnerabilities**.
- Optional task policy checks explicitly forbidden and expected changed-file patterns. Acceptance criteria are displayed **unverified**.
- JSON and Markdown output with line numbers where applicable, severity, diff hash, and no raw matched source text.
- Fully read-only by design: no code from the reviewed repository is run, no provider is called, no changes are made by the reviewer.
- Unit tests use disposable local Git fixtures. They do not download or run arbitrary third-party code.
- `reviewer/experiment.py` now contains opt-in, provider-neutral single/paired reviewer sessions, bounded Git inputs, external-code-upload denial by default, anchored JSON findings and fail-closed parsing. An optional `reviewer/ollama.py` loopback transport and `ai-review-local` CLI are implemented, but **not verified with a real installed model**. There is no hosted provider integration and no claim of verified native child-agent isolation.

## Run

Use Python 3.11+ and Git from an ordinary checkout of this repository.

    python -m reviewer review --repo . --base HEAD~1 --head HEAD --format json
    python -m reviewer review --repo /path/to/project --base main --head feature --policy task-policy.example.json
    python -m unittest discover -s tests -v
    python tools/validate_fixtures.py
    python -m reviewer plan-ai --repo . --base HEAD~1 --head HEAD --mode paired --policy task-policy.example.json
    # Only when a trusted local Ollama model exists and user approves sending code:
    python -m reviewer ai-review-local --repo . --base HEAD~1 --head HEAD --mode single --model gemma4 --confirm-share-with-local-model

Exit codes: 0 = review completed; 2 = input/Git/policy error; 3 = triggered --fail-on severity threshold. Default is no gating. No findings does **not** imply code is safe.

## Limitations

This is an offline **static reviewer plus mock-tested independent-review protocol**, not yet a live LLM reviewer. No demonstrated cross-file reasoning, independent reproduction/test execution, semantic task verification, native agent isolation, cloud-provider adapter or verified fix closure exists yet. The local Ollama model adapter is implemented but has only fake-transport evidence. Only added lines are scanned by these three rules. Very large diffs are rejected; uncommitted edits are ignored. The production stack and release status remain undecided.

## Next development slice

1. Verify the existing Ollama loopback adapter on a trusted real local model (confirmation required), after fixing CI and reviewing its privacy boundaries. The adapter enforces a fixed endpoint, bounded output, token prediction budget and timeout; this does not guarantee cloud-free inference if the Ollama model is remotely backed.
1a. A hosted model adapter still requires an explicit code-upload policy, network destination restrictions, cost controls and a separate go/no-go.
2. Extend source-backed validation beyond added lines and test the isolation claims on real host agents; current outputs remain hypotheses with basic redaction.
3. Evaluate blinded against CodeRabbit, Codex and Claude on identical pinned ReviewBench fixtures.
4. Implement human-approved fix verification after real evidence exists.

## Experimental checkpoint — 2026-11-09

See [EGM independent review experiment](EGM_EXPERIMENT.md). Twenty-three new offline tests passed on a local replica of the relevant existing Git components and policy types, using fake reviewer sessions, fake Ollama responses and a disposable local HTTP server for protocol/redirect checks. The full GitHub branch suite and external model behavior have **not** been verified. No model was contacted and no API key was used.

## CI and gates

The private repo's initial GitHub Actions run failed with no job steps shown. Local test PASS is **not** GitHub-hosted CI PASS. See GitHub issue #1. Do not claim a stable release or merge until CI and owner review are complete.

## Orbit boundary

Orbit may coordinate planning, tasks and handoff once a real Orbit runtime is available. Its runtime has not been invoked to implement or execute this branch. This is a standalone product with its own GitHub history.
