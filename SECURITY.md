# Security policy — pre-release reviewer

**Current support status:** Development-only private pre-release (`0.1.0.dev0`).
No published release, security maintenance SLA, or supported production
version exists yet. Do not use reviewer output as an authorization to deploy or
merge code.

## Reporting a vulnerability

Please **do not** open a public issue containing exploit details, tokens,
confidential code, private repository information, or credentials. Use
[GitHub's private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/working-with-repository-security-advisories/configuring-private-vulnerability-reporting-for-a-repository)
if the repository owner has enabled it. Otherwise contact the repository
maintainer through a private channel before sending sensitive details.
A public disclosure contact must be confirmed before any public launch.

When reporting, provide a minimal synthetic reproduction, exact version/commit,
impact, and affected trust boundary. Never include real secrets.

## Trust boundaries

- Git diffs, filenames, task policies, analyzer output, and model text are
  untrusted input.
- CLI/MCP static review (`review`, `review-worktree`, MCP tools) is read-only
  and does not run project tests, apply patches, or invoke models.
- MCP requires an explicit `AICODE_REVIEW_ROOT`, canonicalizes paths, and
  rejects symlink/path escapes (`OUTSIDE_ALLOWED_ROOT`).
- **BYOK AI review (`ai-review`)**: sends bounded, chunked diffs only after
  explicit `--confirm-upload` (or `--confirm-share-with-local-model` for
  loopback/Ollama), blocks detected secrets on the full diff before chunking,
  enforces HTTPS for non-loopback targets, denies HTTP redirects, and closes
  error response bodies.
- **Local Ollama experiment (`ai-review-local`)**: requires
  `--confirm-share-with-local-model`; a loopback endpoint does **not** certify
  that inference stays local.
- **Opt-in external analyzers (`analyze` / `--analyzers`)**: disabled by
  default, never install tools, execute with `shell=False`, timeouts, and
  bounded output files. Repo-config analyzers (`mypy`, `eslint`, `tsc`,
  `go_vet`) require `--allow-repo-tools`. `semgrep` disables network downloads
  and metrics and requires a local `--semgrep-config`. `gitleaks` matches are
  redacted; `semgrep` rule IDs strip local config paths.
- **GitHub PR publisher (`pr-publish`)**: dry-run by default; requires
  `--publish` and `GITHUB_TOKEN`, submits `event: "COMMENT"` only (never
  `APPROVE`/`REQUEST_CHANGES`), enforces HTTPS for non-loopback targets, denies
  redirects, and scrubs sensitive fields. The example workflow
  `integrations/github/pr-ai-review.yml.example` is **not** installed and uses
  `pull_request` (never `pull_request_target`) while blocking fork PRs.
- Findings and missing warnings are **not** security certification.
- GitHub hooks and PR workflow examples are not enabled by default.

Before public launch: confirm the private reporting channel, verify outbound
data-flow guarantees, complete independent security review covering path
traversal, secret redaction, prompt injection, token permissions, resource
limits, and model data transfer. See [release checklist](docs/RELEASE_CHECKLIST.md).
