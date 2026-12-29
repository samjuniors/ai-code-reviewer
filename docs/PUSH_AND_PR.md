# v0.3 — Before-push and GitHub pull-request checks (development only)

**Status:** Implemented in the standalone reviewer development branch; not installed into anyone's coding agent or Git repository, not merged or released. Both features execute the **existing limited static rules**. They do not perform the full AI semantic review or auto-fix.

## 1. Opt-in pre-push guard

The [Git pre-push protocol](https://git-scm.com/docs/githooks) gives the hook a row per attempted ref update: local ref, local object ID, remote ref and remote object ID. The reviewer **parses those rows without contacting the remote** and compares exact committed Git objects.

```sh
# Preview a candidate guard using the Git hook's four-field stdin format.
printf 'refs/heads/demo LOCAL_SHA refs/heads/demo REMOTE_SHA\n' |
  python -m reviewer pre-push-check --repo /trusted/project --fail-on high
```

The four-field values must be **real full-length Git commit IDs**; the above tokens are explanatory placeholders. Return code 0 means no *configured high-severity static rule* triggered; return code 3 blocks on static findings or unresolved Git refs; malformed input returns exit code 2 and also aborts the hook. This is **not** a clean-code certification.

The [optional sample](../integrations/git-hooks/pre-push.example) may be copied by the owner into a project's `.git/hooks/pre-push` after review and permission. It is NOT installed by this repository.

For a *new* remote ref, the remote object ID is all zeroes. This is blocked unless the user supplies `AICODE_PUSH_BASE` (a trusted full SHA) explicitly. The tool must not assume `HEAD~1` or guess the intended upstream. It also blocks non-fast-forward history rewrites, missing commits and oversized diffs. A deleted ref is skipped because no code is being pushed. Multiple refs are checked individually; any blocking ref aborts the operation.

**Caveats:** Git's `--no-verify` can bypass local hooks; a pre-push hook is not tamper-resistant enforcement. It does not analyze uncommitted edits, untracked files, model correctness, tests, dependencies or a GitHub organization's branch protection. The existing `review-worktree` command separately covers tracked staged/unstaged changes.

## 2. Opt-in GitHub PR check (safe static report)

The [GitHub workflow example](../integrations/github/pr-review.yml.example) is **not** placed inside `.github/workflows` and therefore doesn't start automatically. Owner may copy it to `.github/workflows/ai-code-review.yml` after the reviewed checker has been merged into a trusted base branch, CI access works, and an authorized security review is complete.

The proposed `pull_request` workflow:

1. Uses only `permissions: contents: read`, with no model keys, no PR write token, no comments, no auto-merge.
2. Checks out the exact **trusted PR base SHA** into `trusted/`, and exact **untrusted PR head SHA** into `candidate/`. Both disable checkout credential persistence.
3. Verifies actual Git HEAD hashes against the event SHAs and imports only the candidate Git objects into the trusted checkout.
4. Executes `python -m reviewer pr-check` **from trusted/**, not from the PR checkout.
5. Writes a sanitized static finding summary to the runner's `GITHUB_STEP_SUMMARY` and optionally emits escaped GitHub warning annotations.
6. Fails the job on recognized high-severity static patterns by default. An empty finding list still means UNVERIFIED, not a real bug-free review.

**Important:** This setup is an *initial static-check candidate*, not a production GitHub App. Its security has not been independently audited on fork PRs, large diffs, malicious filenames, workflow-file changes or runner variations. GitHub `pull_request` execution and dependency-version protections should be reviewed again before deployment. Do not move it to a privileged `pull_request_target` trigger to gain comment permissions. See [GitHub's safer pull_request_target guidance](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target) and the [checkout action](https://github.com/actions/checkout).

## 3. Local CLI PR summary without Actions

```sh
python -m reviewer pr-check --repo /trusted/repo --base BASE_SHA --head HEAD_SHA --fail-on high
```

This reads two committed objects and prints a Markdown summary. It does not access GitHub, publish comments, call models or edit project source. Only if a trusted caller intentionally passes an existing absolute `--summary-file` does it append summary text to that file. `--emit-annotations` produces properly escaped workflow warnings, useful in the GitHub example.

## 4. What remains for a CodeRabbit-class commercial product

- [ ] Resolve private GitHub Actions CI blocker before using Actions as a release gate.
- [ ] Full test-suite run in a real checkout; currently *new isolated* pre-push and reporting tests passed, but no full hosted CI.
- [ ] Test real pre-push hooks on Windows, Linux and macOS, including new branches, multiple refs and failure recovery.
- [ ] Test fork PRs and base/head pinning in a disposable GitHub repo without secrets or write permissions.
- [ ] Add a proper GitHub App, deduplicated inline comments, installation/webhooks and safe provider rate limits.
- [ ] Add semantic context and evidence-backed verification using actual approved AI models.
- [ ] Add verified, approved agent repair loop, task-acceptance checks and actual regression-test execution.
- [ ] Compare on the exact same pinned ReviewBench PRs and negative controls against CodeRabbit and others.

**No claim of greater accuracy, fully autonomous fixes, automatic PR comments, or production readiness has been established.** Orbit remains optional; any host that can execute the standalone CLI can use this pipeline without Orbit.

## Draft hardening: untrusted summary strings (2026-11-18)

The opt-in PR report renders file paths and descriptions as plain text in a
GitHub Markdown table. Since those strings could contain attacker-chosen
Markdown image/link syntax or control characters, the renderer escapes inline
Markdown constructs and replaces terminal controls. New offline tests cover
image/link payloads and normal filename display. The report remains static,
read-only and **unverified**; this is not approval to deploy the example Actions
workflow or merge this development branch before CI and native-host testing.

## Draft hardening: workflow annotation controls (2026-11-18)

Workflow command metadata and message fields are now sanitized before
percent-encoding. CR/LF retain GitHub's `%0D` / `%0A` format, while terminal
escapes, NUL, C1 controls and Unicode line separators are replaced with
spaces. Annotations reject Boolean and oversized line-number values.
This avoids emitting untrusted control sequences to CI logs but does not
establish full production security. Keep this draft, opt-in-only workflow
unenabled pending full repository tests and hosted runner acceptance.
