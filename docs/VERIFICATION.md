# Verification and evidence index

**Dated 2026-11-21.** This page separates actual verified historical results from proposed future tests. A past test result applies to its **exact commit and environment only**.

| Claim / gate | Evidence | Scope | Status |
| --- | --- | --- | --- |
| Python unit suite at agent-finding implementation | Windows Python 3.12; 144 discovered, 143 passed, 1 skipped, 0 failed at `f5afe2e0e2423c5638db8f9eaf8831522a7d231b` | Local disposable fixtures; symlink privilege unavailable | HISTORICAL PASS / 1 SKIP |
| Ten pinned benchmark cases | `python tools/validate_fixtures.py` at above code checkpoint | Metadata/integrity only; no accuracy scores | HISTORICAL PASS |
| Wheel/sdist install | Fresh Windows virtualenv smoke at above code checkpoint | CLI + 8 MCP tool entrypoints | HISTORICAL PASS |
| Native Codex MCP | Codex CLI 0.166.0 on synthetic disposable diff; `code_review_plan_ai` followed by `code_review_validate_agent_findings` | Successful protocol/location check only; acceptance=false | HISTORICAL PASS |
| Optional Orbit MCP | Synthetic Codex + Orbit Core 0.31.0 dual-server checkpoint preview and authorized synthetic save/readback | Reviewer's own write/approval=false; no real project | HISTORICAL PASS |
| Native Claude | Claude Code 2.1.307 attempted 2026-11-19; model API retries prevented tool result | No completed reviewer tool invocation | NOT VERIFIED |
| Native Antigravity | No verified completed native handshake/tool results | — | NOT RUN |
| GitHub Actions hosted validation | Run [44273955874](https://github.com/samjuniors/-ai-code-reviewer/actions/runs/44273955874): GitHub annotation says recent payments failed **or** spending cap insufficient; runner_id=0, 0 steps; docs-only [44464569866](https://github.com/samjuniors/-ai-code-reviewer/actions/runs/44464569866) also failed | Not evidence of a test failure | BLOCKED — OWNER BILLING |
| PR #10 newer quoted-path change | Head `900e64aca67e645b6322fd8e8d046245a1c50f59`, diverged from PR #12 head `be720885b327eea92145571d7f012a3a92b98152` | Compare and full regression need rerun after integration | NOT INTEGRATED |
| Handoff-docs commit | Docs-only, built atop PR #12's `be720885...` | No Python tests or host acceptance rerun | NOT RUN |
| Benchmark scoring, production App/PR flows, license, privacy release signoff | No accepted evidence | Includes real vendor quality, costs and false positives | BLOCKED / NOT RUN |

## Safe reproducibility commands

```sh
git status --short
git branch --show-current
git rev-parse HEAD
python tools/validate_fixtures.py
python -m unittest discover -s tests -v
python tools/release_preflight.py
```

Use a trusted checkout and existing approved dependencies. Record dates, OS/Python versions, commands, exit codes and evidence when rerun. `tools/release_preflight.py` intentionally cannot grant publication; a failure or `BLOCKED` due to missing license/dev version is expected, not permission to publish. Avoid printing or committing confidential logs.

References: [PR #12](https://github.com/samjuniors/-ai-code-reviewer/pull/12), [PR #10](https://github.com/samjuniors/-ai-code-reviewer/pull/10), [issue #1](https://github.com/samjuniors/-ai-code-reviewer/issues/1), [Actions recovery](ACTIONS_RUNNER_RECOVERY.md), [release checklist](RELEASE_CHECKLIST.md).
