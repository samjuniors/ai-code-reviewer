# v0.2 development — review, repair and CI recovery

**Status:** Read-only orchestration primitives are implemented. This is **not**
a self-driving, verified fixer. Coding agents perform actual edits and
authorized test commands in their own host environments.

## User workflow: agent-first and Orbit-optional

```text
User task / acceptance criteria
   |
Coding agent implements a change
   |
code_review_worktree (staged/unstaged/all) or code_review_static (commit range)
   |
No findings -> explicit unverified warning; user decides about broader tests
Findings -> code_review_fix_plan -> human/host authorization -> coding agent edits
   |
Host runs approved tests and CI -> code_review_ci_triage if failed
   |
Fix committed -> code_review_fix_recheck -> human inspection and real tests
   |
Orbit review/checkpoint (optional) OR standalone agent/human approval
   |
Push/PR (user/host approval; automated PR bot not yet implemented)
```

The reviewer never gives its own agents permission to write, install,
execute code, commit, push, post PR comments, approve or merge. Standalone agents
can implement a bounded repair under their **existing** host permission model.

## CLI examples

The reviewer package requires Python 3.11+ and Git. It must be installed
or importable in the terminal being used.

```sh
# Before commit: reviews TRACKED staged changes; lists untracked files as exclusions
ai-code-reviewer review-worktree --repo /path/to/project --scope staged
# During coding: reviews unstaged tracked edits (untracked contents remain excluded)
ai-code-reviewer review-worktree --repo /path/to/project --scope all

# Once a commit range exists, save the JSON report outside tracked source
ai-code-reviewer review --repo /path/to/project --base BASE --head HEAD --format json > /private/review.json

# Produce static, unapproved fix tasks
ai-code-reviewer fix-plan --review /private/review.json --attempt 0
# A separate authorized coding agent applies a patch; a real test job must be run.
ai-code-reviewer fix-recheck --repo /path/to/project --review /private/review.json --new-head FIX_COMMIT

# CI: save the provider metadata and optional redacted log excerpt as a bounded JSON record
ai-code-reviewer ci-triage --input /private/ci-record.json
```

The CI record accepts `conclusion`, `status`, `steps`,
`log_excerpt`, `provider`, and `run_id`. `steps` may be
`null`, or a list containing `name`, `conclusion`, `status`
and `log_excerpt`. The tool never includes original logs in results.

## MCP tool names (all read-only)

- `code_review_static`: immutable committed diff static checks.
- `code_review_worktree`: staged/unstaged/all tracked working changes.
- `code_review_plan_ai`: metadata for single/paired experiments; no model call.
- `code_review_orbit_gate`: conservative Orbit evidence, not approval.
- `code_review_fix_plan`: deterministic fix tasks and bounded retry budget.
- `code_review_fix_recheck`: inspect known patterns in later descendant commit.
- `code_review_ci_triage`: classify caller-supplied CI evidence; no API call or rerun.

MCP clients must scope `AICODE_REVIEW_ROOT` to an explicit project.
File path traversal outside that root is rejected. The reviewer does not
contain a shell-execution or model-upload MCP tool.

## Fix-gate semantics

- `READY_FOR_AUTHORIZED_AGENT`: a bounded task may be presented to a coding
  agent, but host/owner permission must exist separately.
- `ESCALATE_TO_HUMAN`: retries exhausted.
- `STILL_DETECTED`: the known rule's pattern still occurs in the targeted
  post-fix file.
- `NOT_DETECTED_NEEDS_TESTS`: the pattern is absent, but the fix is **not**
  proven correct. Missing/renamed files and unsupported rule IDs are
  `NEEDS_HUMAN_VERIFICATION`.
- `NEEDS_VERIFICATION`: tests, scope check and human review remain necessary.
- `NO_JOB_STEP_EVIDENCE`: GitHub/CI reports failure but no failed job
  step or log has been supplied. Do not edit app code based on this metadata.

## Known GitHub CI blocker

The latest observed PR validation run #45564520196, for prior code commit de411ee, failed before runner assignment: the metadata job has runner_id=0, an empty runner name and **zero executed steps**. No run is currently observed for code head 3d26a08. The job-log asset is unavailable, so there is no hosted test evidence for the current head. Do not edit application code or weaken workflow permissions to treat the prior run as a test failure.

Earlier run #44273955874 carried a GitHub annotation stating that recent account payments had failed **or** the spending limit needed to be increased. This establishes a billing/payment-or-spend-cap restriction class for that run, but does not identify which subcause applies. The owner must inspect the paying account's Billing & plans, payment status, Actions usage and spending cap. See ACTIONS_RUNNER_RECOVERY.md and issue #1.

After the owner confirms the restriction is cleared, rerun the existing workflow and verify a real runner ID, executed steps, logs, fixture validation and full test suite. Local Windows results at 3d26a08 (152 run, 151 pass, 1 symlink skip on Python 3.11/3.12/3.14; ResourceWarning treated as error) do **not** replace hosted CI. Do not change billing, add secrets, broaden token permissions, or execute untrusted PR code as a workaround.

## Caller-reported behavior evidence

`fix-recheck --behavior-evidence PATH` accepts a local JSON object containing
a `checks` array. The existing `code_review_fix_recheck` MCP tool accepts the
same array as `behavior_evidence`. Each record contains:

- `issue_id` from the original report's fix plan.
- `check_sha256`, the lowercase SHA-256 digest of the symptom check the host
  says it used at both revisions. The host can keep the command and logs local.
- `baseline` and `candidate` objects with exact `head_sha` values and an
  `outcome` of `SYMPTOM_OBSERVED`, `SYMPTOM_ABSENT`, `BLOCKED` or `NOT_RUN`.

The recheck rejects stale revisions, duplicate or unknown issue IDs and
unexpected fields. A symptom observed on the original revision and absent on
a different descendant produces `CALLER_REPORTED_CHANGE`. Other supplied
pairs are `INCONCLUSIVE`, and omitted records are `NOT_PROVIDED`. Static
results remain independent. The reviewer executes no test, verifies no
attestation and grants no merge approval.

## Constraints and future work

- Static checks recognize only a few conservative Python/security patterns,
  including private keys, AWS IDs and selected GitHub/OpenAI token formats.
  Coverage is not exhaustive; rules may miss bugs or flag benign code and
  cannot replace semantic AI review.
- The fix planner accepts only known static rule IDs. It does not turn
  arbitrary untrusted model recommendations into executable instructions.
- Uncommitted reviews intentionally **exclude untracked file contents**;
  inspect or stage those files before assuming review coverage.
- This version does not automatically run authorized tests, fix code, install
  hooks, fetch GitHub logs, post PR comments, use GitHub App permissions,
  or prove fixes with a reproducer.
- Need verified host integration, sandboxed agent execution with explicit
  approvals, tests, PR/GitHub provider integration and real benchmarks.

## Acceptance

Do not merge this branch into main until full clean-checkout tests and
CI/host checks pass, including no-step CI classification and denied-permission
behaviors. No standalone commercial launch until measurable performance,
privacy and customer support gates are met.

## Optional pre-push and PR static gate (v0.3 draft)

After testing and human authorization, developers may use `pre-push-check` through the optional hook sample to block pushes with known high-severity static patterns. A first push to a new ref requires an explicit trusted base SHA; force pushes/unknown remote objects block for manual review. The PR workflow example uses read-only token permissions and trusted-base code only, producing sanitized GitHub summaries and warnings; it has not been deployed. See [PUSH_AND_PR.md](PUSH_AND_PR.md). Neither gate performs automatic bug fixes, model-based review, tests or GitHub PR comment posting.

## Git path-quoting review coverage (v0.4 draft)

Git's ordinary textual patches quote paths containing tabs, non-ASCII characters or
other special bytes. The committed and tracked-worktree static parsers now bind
patch sections to canonical NUL-delimited `git diff --name-only -z` paths rather
than relying on display-quoted `+++ b/` headers. A section/path count mismatch
blocks with `DIFF_PATH_COUNT_MISMATCH` instead of silently showing zero findings.
Disposable Git regression cases cover tab and Unicode filenames and staged edits.
This improves narrow static coverage only; it does **not** mean semantic correctness,
whole-repository coverage, or production acceptance. Full clean-checkout and
native Windows/IDE suites remain required before release.

## Disposable host-executed fix-cycle regression (2026-11-18)

`tests/test_host_fix_acceptance.py` exercises a real Git baseline → detected
`shell=True` warning → bounded read-only fix plan → host-applied candidate
commit → independent host behavior checks → conservative reviewer recheck.
The subprocess call is mocked for both versions; the fixture never spawns
a shell or changes a real user project. The test hashes its actual behavior
check source and ties before/after observations to the exact Git SHAs.

`CALLER_REPORTED_CHANGE` remains **unverified caller evidence**, even when
the host's independent behavior check succeeds. The reviewer must continue
returning `fix_verified=false`, `tests_run=false` and
`merge_authorized=false`, because it did not run or attest those checks.
This test is a workflow safety regression, not authorization to automate
arbitrary agent writes, install hooks, or publish a production release.

## Host-authored AI review evidence (experimental)

A host coding agent may call `code_review_validate_agent_findings` or use
`validate-agent-findings` to bind its own potential findings to the exact
added lines of a pinned diff. This separate evidence path is **not** a
pre-approved coding instruction, automatic fix task, proof of correctness,
or replacement for independent behavioral tests. See
[AGENT_REVIEW_EVIDENCE.md](AGENT_REVIEW_EVIDENCE.md) for the required SHAs,
diff digest, input schema, and fail-closed rules. Model source transfer and
host permissions remain the caller's responsibility. The reviewer does not
run or select an LLM for this operation.

## Git source-line delimiter hardening (2026-11-21)

The Git patch parser now splits only on LF, the Git diff record separator.
The general `str.splitlines()` also treats U+0085, U+2028/U+2029,
vertical tab, form feed and embedded CR as line breaks even when they are
part of a **single added source line**. That could lose a static-rule match
after a Unicode separator or report incorrect line numbers. Regression cases
cover direct parsing, committed Git diffs and staged worktree review. These
tests do not constitute a complete Python suite, semantic-code review, or
production release approval.
