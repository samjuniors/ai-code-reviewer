# EGM-inspired independent review experiment — design and safety gate

**Status:** Experimental protocol and offline mock tests implemented on `dev/v0.1.0-local-reviewer`. An optional fixed-loopback Ollama adapter is now implemented, but **no real model has been invoked**. There is no hosted AI provider, live native subagent, model bill, benchmark score, automatic code fix, or GitHub merge.

## Why two reviews?

The [Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model) separates deep-context design authorship from fresh-context skeptical reviewers. We are testing a related, but different, idea for **code changes**:

- **Contextual reviewer (A):** sees an immutable committed Git diff and explicit acceptance criteria, with emphasis on correctness, security and task coverage.
- **Independent reviewer (B):** sees the same immutable diff and user criteria but no first review, author conversation or prior findings; its instructions challenge assumptions.
- **Human:** decides whether any result warrants changes. Neither reviewer may edit, approve or merge code.

This does **not** install EGM, copy its code or make Orbit a dependency. The output of A is never forwarded to B by this runner.

## Implemented

`reviewer/experiment.py` provides a provider-neutral ReviewBackend / ReviewSession interface with modes `single` (A) and `paired` (A+B). Each role must obtain a distinct session ID. Duplicate IDs are rejected **before model requests**. Actual host-level instruction isolation is a separate integration gate, not established by unique identifiers alone.

`prepare_packet` reads a bounded exact base/head Git diff, records added-line positions, rejects oversized inputs and recognizable credential patterns, and includes explicit criteria from an optional task-policy file. This is a best-effort preflight, **not comprehensive secret detection**.

`run_experiment` refuses an external backend unless its caller supplies `allow_external_code=True`. An explicit-consent local Ollama CLI exists; no hosted external provider or automatic cloud upload command is shipped. The `plan-ai` CLI prints only metadata, never diffs or acceptance-criteria text, and calls no model.

Model responses must be a JSON object with a findings array of at most ten entries. Each finding is required to cite an added line in a changed path, with a recognized severity and category. Invalid locations are rejected and counted, not silently trusted. Recognized key patterns in text are redacted, but undiscovered secrets may remain. Every output remains `verification_status=unverified`. Missing sessions, malformed outputs and model exceptions produce FAILED/PARTIAL, not false clean passes.

## Offline usage

Python 3.11+ and Git:

```bash
python -m reviewer plan-ai --repo /path/to/project --base BASE_SHA --head HEAD_SHA --mode paired --policy task-policy.example.json
python -m reviewer plan-ai --repo /path/to/project --base BASE_SHA --head HEAD_SHA --mode single
python -m unittest discover -s tests -v
```

The local `review` command remains a separate deterministic static reviewer. A future caller could use `prepare_packet` and `run_experiment` with an explicitly configured backend, but no external backend has been connected.

## Local verification evidence and limitations

The new `tests/test_experiment.py` uses disposable Git repos and fake local provider sessions. It checks session uniqueness, consent blocking, source and criteria non-disclosure in plan output, malformed-result handling, fabricated path rejection, credential detection/redaction, bounded inputs/outputs and read-only Git behavior.

**23 new experiment and local-adapter tests passed locally** with stubs. They do not validate real model accuracy or native subagent isolation. GitHub-hosted Actions CI has previously failed before job steps appeared; [issue #1](https://github.com/samjuniors/-ai-code-reviewer/issues/1) remains open, and no green remote CI is claimed.

## Remaining development and experiment gates

1. Review source and run the entire test suite in the real checkout.
2. Diagnose GitHub Actions runner failure; do not merge until validation is genuinely green.
3. Implement a live provider only after destination restrictions, explicit user code-upload consent, data risk review, per-request token/time budgets and cost controls are added. Never use production credentials in the unit tests.
4. Prove context isolation with actual host-native child evidence where supported. EGM documents that fresh sessions can inherit user/project instruction files; treat instruction exposure as **unverified** until tested.
5. Blind-test single vs paired reviews on pinned ReviewBench PRs plus clean controls, recording actual true/false positives, high-severity recall, time, failures, human usefulness and cost.
6. Consider extra specialist roles only when measured benefit justifies complexity and expense. Keep Orbit optional.

## Primary sources

- [Google EGM source and architecture](https://github.com/google/elephant-goldfish-model/blob/main/docs/designs/architecture.md)
- [EGM host compatibility and isolation caveats](https://github.com/google/elephant-goldfish-model/blob/main/docs/harnesses.md)
- [EGM test evidence](https://github.com/google/elephant-goldfish-model/blob/main/TESTING.md)
- [ReviewBench fixtures](https://github.com/review-bench/ReviewBench/tree/main/corpus/test)
- [Notion research](https://app.notion.com/p/4114f681d4888170856ec07c7524e88c)

## Optional local Ollama command (code only, live validation pending)

```bash
python -m reviewer ai-review-local --repo /path/to/project --base BASE_SHA --head HEAD_SHA --model gemma4 --mode single --confirm-share-with-local-model
```

The command uses JSON output and returns exit code 4 for failed/partial model runs; code still stays unchanged. `--mode paired` sends two independent requests, not native subagents. All local-model findings remain UNVERIFIED; no automatic approval, PR posting, fix or merge.
