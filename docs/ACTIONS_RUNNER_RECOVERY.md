# GitHub Actions private-runner billing blocker — verified

**Status: owner billing action required; do not change code to bypass a failed runner.**

## Evidence at 19 November 2026

The private repository `samjuniors/-ai-code-reviewer` has GitHub
Actions enabled and `allowed_actions=all`; default workflow permissions
are read-only. Its PR validation jobs repeatedly reported
`runner_id=0`, no runner name and **zero executed steps**.

Using the authenticated GitHub CLI on a connected Windows PC, the owner
queried [run #44273955874](https://github.com/samjuniors/-ai-code-reviewer/actions/runs/44273955874):

```powershell
gh run view 44273955874 -R samjuniors/-ai-code-reviewer
```

The GitHub **annotation** explicitly stated:

> The job was not started because recent account payments have failed or
> your spending limit needs to be increased. Please check the 'Billing &
> plans' section in your settings.

This is definitive evidence for a **billing/payment or spending-limit
restriction on runner scheduling**. It does not prove whether a failed
payment or a spending cap is the applicable subcause. A separate message
about `ubuntu-latest` image migration is informational and is not the
reason the job failed before being scheduled.

## Owner recovery procedure

1. Open [GitHub billing settings](https://github.com/settings/billing) for
   the account or organization that pays for private repository Actions.
2. Inspect payment failures, outstanding balances, Actions usage,
   budgets and spending limits. Resolve the actual issue shown by GitHub.
   Never paste payment details or billing credentials into code, issues
   or review logs.
3. After GitHub confirms the restriction is lifted, rerun the failed job
   from its Actions run page. Do **not** enable any untrusted pull-request
   code execution, new secrets or token write permissions as a workaround.
4. For the rerun, collect the real runner ID, job steps and logs; confirm
   that fixture validation and the Python test suite both execute and
   pass. A successful local Windows suite does not replace hosted CI.
5. Confirm Linux Git path/symlink safety tests and the intended supported
   Python version matrix. Only then mark the hosted-CI gate passed in
   [release checklist](RELEASE_CHECKLIST.md).

**Until the owner resolves the billing/account restriction**, continue
local review and tests only. Do not merge, tag, change repository visibility,
ship distributions, or claim that hosted CI is green.

## Related integration acceptance

- Native Windows **Codex → reviewer MCP**, and a synthetic Codex + Orbit
  Core handoff, previously passed with unverified review evidence.
- On 19 November, Claude Code CLI `2.1.307` was available and a
  synthetic read-only MCP check was attempted with a temporary config.
  Its model API entered repeated retries before an accepted tool result.
  The test was stopped and the temporary MCP config removed. **Native
  Claude tool acceptance remains NOT VERIFIED.** This does not establish
  a defect in the reviewer itself.
- Antigravity native host acceptance remains not established.

See [issue #1](https://github.com/samjuniors/-ai-code-reviewer/issues/1)
for the original and comparative runner evidence.

## Follow-up evidence — 25 November 2026

The newest observed run #45564520196, on prior commit de411eebe6b3bf62cdf5005297e001c9ab326916, again failed before runner assignment. Its metadata job reports runner_id=0, an empty runner name and **zero steps**. The job-log download is unavailable; no application test ran and no new root-cause annotation was available for this run. The preceding runs #45562116366 and #45555633347 had the same no-runner/no-step outcome. No run is currently observed for code head 3d26a08056890c79cdc6feb4c745cecb6071256d.

The earlier run #44273955874 annotation explicitly identified failed account payments **or** an insufficient spending limit as the reason that job was not started. The owner must inspect the actual paying account and determine which condition applies. Do not assume the newer run has been fixed, and do not change workflow permissions or run untrusted code to bypass the restriction.

Local Windows verification at 3d26a08 passes 152 tests (151 passed, 1 skipped) on Python 3.11.15, 3.12.10 and 3.14.5, with ResourceWarning treated as an error on all three runtimes. This is not hosted CI acceptance.
