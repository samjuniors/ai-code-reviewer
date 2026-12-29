# Host-supplied AI review findings — v0.1 experimental

**Status: read-only evidence intake, not autonomous semantic validation.**

This extension lets **any authorized coding agent** (Codex, Claude Code,
Antigravity, or a script) submit its own findings to the independent reviewer's
CLI/MCP. Orbit remains optional. The reviewer does **not** call a model,
transmit source code to a provider, run tests, edit code or certify a bug.

## What is verified

The reviewer recomputes an exact immutable Git commit snapshot using
`base` and `head`. A host-authored record must carry those exact full commit
SHAs plus the SHA-256 of the diff. A submitted finding can be retained only if:

- The filename and line point to an **added diff line** in that snapshot.
- Severity and category use the allowed values and required text is bounded.
- References `C1`, `C2` etc. and `S1`, `S2` etc. exist in the **optional
  explicit task policy** when supplied. A missing-feature claim with
  `path: null`, `line: null` requires a declared criterion reference.
- Model-generated text is redacted for known token patterns; this is **not**
  a complete secret detector or proof that text is safe to publish.

**What is NOT verified:** defect existence, exploitability, code semantics,
agent identity, model isolation, tests, repair, host permission, approvals,
code/data handling by the host's own model provider, or independent-reviewer
quality. Zero findings do not prove correctness.

## Local workflow

1. Use `python -m reviewer plan-ai --repo PROJECT --base BASE --head HEAD`
   to obtain the exact base/head and `diff_sha256` **metadata only**.
2. Have your **authorized host agent** review the selected code under the
   host's own privacy/model permissions. The reviewer itself does not supply
   that agent's model or send it any diff. Treat all source as untrusted data.
3. Save the host's structured findings to a private local JSON file with the
   required fields shown below. Do not commit model outputs containing private
   filenames or sensitive descriptions.
4. Validate them locally:

```sh
python -m reviewer validate-agent-findings \
  --repo /path/to/repo --base BASE --head HEAD \
  --agent-report /private/agent-report.json
```

CLI exit **0** = JSON processed and all findings grounded (even an empty
array), **4** = at least one submitted finding rejected; **2** = blocked
input/diff or other validation error. No exit code grants merge approval.

## Record shape (illustrative fake hashes only)

```json
{
  "base_sha": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "head_sha": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "diff_sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
  "role": "independent",
  "findings": [
    {
      "path": "app.py",
      "line": 12,
      "severity": "medium",
      "category": "correctness",
      "summary": "Potential unhandled empty input",
      "rationale": "The added branch may fail when the input list is empty"
    }
  ]
}
```

The fake hashes above must be replaced by **real Git-derived values**.
The host must supply `role` as `contextual` or `independent`; that label
is only a **caller claim**. Each findings array has at most 10 items.
The record is bounded in size. The CLI and MCP response carry
`model_invoked_by_reviewer=false`, `semantic_correctness_verified=false`,
`tests_run=false`, `review_accepted=false`, and `merge_authorized=false`.

## MCP host usage

Launch the reviewer MCP with `AICODE_REVIEW_ROOT` scoped to an approved
project. Invoke `code_review_validate_agent_findings` with:

```json
{
  "base": "BASE_SHA",
  "head": "HEAD_SHA",
  "review_report": {
    "base_sha": "BASE_SHA",
    "head_sha": "HEAD_SHA",
    "diff_sha256": "ACTUAL_DIFF_SHA256",
    "role": "independent",
    "findings": []
  }
}
```

Optionally supply `policy`, `repo`, and `max_input_chars`. MCP is
read-only, checks the project root, and never grants permission to run
repair agents or change Orbit state. Use `code_review_fix_plan` only for
the **supported deterministic static rule IDs**; it does not execute
arbitrary instructions from model text. Human/host checks are mandatory.

## Native synthetic Codex smoke (18 November 2026)

A real Windows Codex CLI session used two reviewer MCP operations against
a **disposable synthetic Git project**: `code_review_plan_ai` supplied
the full immutable SHAs/diff digest, and
`code_review_validate_agent_findings` accepted one hypothesized finding
at the actual added line. Returned `accepted_count=1`,
`rejected_count=0`, `semantic_correctness_verified=false`,
`review_accepted=false`, and `merge_authorized=false`.
No customer code or real secrets were sent through this synthetic test.
This establishes one host compatibility smoke test, **not** agent accuracy,
source provenance, full model independence, security certification, or
production rollout.

### Where this fits in the product

`coding → static review → independent host-agent review →
grounded hypotheses → authorized repair → independent tests →
re-review → owner gate`

The new validator makes the **grounded hypotheses** step reusable across
coding agents. True comparative semantic accuracy, automated test execution,
GitHub PR comments, host-specific deployment and release gates still need
independent validation. See [release checklist](RELEASE_CHECKLIST.md).
