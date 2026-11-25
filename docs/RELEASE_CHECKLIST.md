# Public release gate — AI Code Reviewer

> **2026-11-25 checkpoint:** Still PRIVATE / NOT READY. PR #12 now includes the PR #10 Unicode parser fix and the Ollama HTTPError cleanup. Windows Python 3.11/3.12/3.14 suites pass (149 run, 148 pass, 1 skip). Hosted Actions still has no runner/steps; release preflight is BLOCKED on version and license. See HANDOFF.md and VERIFICATION.md.

**Decision: BLOCKED.** This file records launch criteria, not consent to
change visibility or publish. The repository's primary product is currently
a narrow static checker with experimental, opt-in local AI support. It is
**not a verified CodeRabbit competitor** yet.

## Existing evidence (18 November 2026)

- Draft PR #10 at commit `30f01b4e03bcddf2d58d3ac282622507162b107b`
  added a synthetic host-managed repair test and a native Codex ↔ reviewer
  ↔ Orbit Core v0.31.0 MCP handoff. The reviewer did not approve work.
- Python 3.12.10 on Windows: **127 discovered, 126 passed, 1 skipped** at
  draft PR #10. The release-preparation branch expanded this to **135
  discovered, 134 passed, 1 skipped**; ten pinned fixture records validated
  offline. The skipped Windows case involves symlink creation rights.
- The Python 3.15 suite also passed on retry. A later Windows run exposed an
  intermittent loopback 302 test connection abort before the redirect handler
  ran. That race-prone 302 integration test was replaced with deterministic
  handler/opener checks; the loopback HTTP 200 transport test remains.
- Hosted GitHub Actions run [#44257786957](https://github.com/samjuniors/-ai-code-reviewer/actions/runs/44257786957)
  failed with `runner_id=0` and zero executed steps. Owner investigation is
  tracked in [issue #1](https://github.com/samjuniors/-ai-code-reviewer/issues/1).
  Local Windows success does **not** replace GitHub-hosted CI.

## Latest local QA — 25 November 2026

At code commit f4de8ed0ae9148e15521d08d34b3d35809a22a25, the complete Windows suite passed on Python 3.11.15, 3.12.10 and 3.14.5: 149 tests discovered, 148 passed, 1 skipped, 0 failed for each runtime. Python 3.14 was run with -W error::ResourceWarning. The one skip is the symlink-boundary test, because the test user lacks symlink creation permission. Ten pinned fixture metadata records validated offline.

The offline release preflight remains BLOCKED (exit 3): publishable_version=false and license_selected=false. Latest hosted run #45555633347 still has runner_id=0 and zero steps. Local test success is not hosted CI or release approval.

## Required gates before public visibility, tags, or release assets

| Gate | Current evidence | Decision |
|---|---|---|
| Package build/install and publishable version | Dev wheel and sdist built on Windows; clean-venv CLI smoke passed, but final release version not assigned | PARTIAL PASS |
| Owner-selected public distribution license or commercial EULA | No distribution terms chosen in `pyproject.toml` | BLOCKED — OWNER DECISION |
| Security disclosure channel, review, dependency/SBOM audit | Draft policy and local hardening only | BLOCKED |
| Privacy/contact terms and actual provider data-flow audit | Developer data-flow notes only | BLOCKED |
| Hosted CI (real runner, logs, required tests) | No runner; zero steps | BLOCKED — OWNER/GITHUB |
| Local Windows regression suite | 148 pass, 1 skipped on Python 3.11.15, 3.12.10 and 3.14.5 at PR #12 head f4de8ed | PARTIAL PASS |
| Linux/macOS path and symlink boundary tests | Not completed | NOT VERIFIED |
| Native Codex and optional Orbit integration | Synthetic read-only handoff passed | PARTIAL PASS |
| Native Claude Code and Antigravity integration | Not completed | NOT VERIFIED |
| Live trusted local model review + accuracy scorecard | Fake transport tests only | NOT VERIFIED |
| Same-snapshot CodeRabbit/Codex/Claude benchmark and clean controls | 10 pinned metadata records, no real scored runs | NOT VERIFIED |
| Owner-authorized repair with independent behavioral tests | Synthetic host-managed scenario only | PARTIAL PASS |
| Authenticated least-privilege GitHub PR comments/review | Example workflow only | NOT IMPLEMENTED |
| External user pilot, support, rollback, docs, branding | Not completed | BLOCKED |
| Release notes, license, artifact integrity checks and approval | No published artifact | BLOCKED |

## Release sequence after gates are satisfied

1. Choose a license and publish a verified security/private-reporting contact.
2. Complete a supported Python/OS matrix with full CI and native host QA.
3. Measure reviewer usefulness and false-positive rates against identical
   baselines; do not claim stronger detection without evidence.
4. Complete an opt-in PR integration and permission/privacy review.
5. Build/install/test wheel and sdist in clean environments, document checksums.
6. Have the owner review actual artifacts, changelog, license and legal/privacy
   commitments; approve visibility and publication explicitly.
7. Only then merge reviewed draft PRs in order, tag the verified commit,
   publish a release, and monitor real user issues.

## Licensing and product distribution decision

A **public product launch does not require an open-source GitHub repository**.
The owner can keep source private and distribute a verified CLI binary or
installer under an appropriate commercial EULA, with a licensing/support
process and legal review. That still requires user-facing software terms and
compliant third-party attribution.

Alternatively, a permissive source license (MIT or Apache-2.0) can enable
open-source distribution. Apache-2.0 includes an express patent grant; MIT
is shorter. A source-available license is a third option with different
rights. **No model was selected or applied automatically.** A public GitHub
source repository without an explicit grant would not authorize reuse.
Choose a business model before artifacts or repository visibility change.

Run `python tools/release_preflight.py` for an offline, conservative metadata
report. It cannot verify hosted CI, legal approval or semantic correctness and
never outputs a publication authorization.

## New validation capability — not a cleared launch gate

A separate read-only CLI/MCP tool now checks externally authored AI findings
for exact Git snapshot identity and added-line grounding. It does **not**
validate semantic truth, model provenance or safety, and it does not invoke
models or execute repair tests. Synthetic fixtures exercise fabricated lines,
stale hashes, omitted-criterion references, privacy redaction, MCP boundary
and no-approval behavior. Public model quality, consent, PR automation,
host installation and hosted CI remain **BLOCKED** until independently tested.

**Agent-evidence milestone Windows QA (2026-11-18):** 144 tests discovered,
143 passed, 1 skipped (Windows symlink permissions), 0 failures on Python 3.12.
The 10 fixture-metadata records validated. A fresh isolated wheel install
exposed all 8 read-only MCP tools, and a synthetic native Codex session
completed a grounded-host-finding validation without review approval.
These tests do not clear hosted CI or production-model accuracy gates.

## Verified private Actions runner root cause (19 November 2026)

The private reviewer Actions runs do not start because GitHub explicitly reports a **failed account payment or insufficient spending limit**. This was recovered from the authenticated `gh run view` annotation, not inferred from zero-step logs. See [runner recovery and owner instructions](ACTIONS_RUNNER_RECOVERY.md). The exact billing subcause and its resolution remain **owner-only and pending**. Hosted CI stays **BLOCKED**.

A Claude Code 2.1.307 synthetic MCP test was attempted on 19 November, but the model service repeatedly retried without completing a reviewer tool call. Native Claude acceptance remains **NOT VERIFIED**; no reviewer code defect was established. Temporary test configuration was removed.
