# Security policy — unreleased reviewer

**Current support status:** Development-only private prototype. No published
release, security maintenance SLA, or supported production version exists yet.
Do not use reviewer output as an authorization to deploy or merge code.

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

- Git diffs, filenames, task policies and model text are untrusted input.
- CLI/MCP static review is read-only and does not run project tests or patches.
- MCP requires an explicit `AICODE_REVIEW_ROOT`; reject symlink/path escapes.
- Optional Ollama review requires `--confirm-share-with-local-model`; a
  loopback Ollama endpoint does **not** certify that the model stays local.
- Findings and missing warnings are **not** security certification.
- GitHub hook and PR workflow examples are not enabled by default.

The security audit must cover path traversal, secrets in stderr/logging,
prompt injection, token permissions, resource limits and model data transfer
before publication. See [release checklist](docs/RELEASE_CHECKLIST.md).
