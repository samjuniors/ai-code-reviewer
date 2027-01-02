# Data handling and privacy boundaries (pre-release)

This describes **current source behavior**, not a legal privacy policy for a
hosted service. No hosted service is offered by this repository.

## Zero-network local modes

The static CLI (`review`, `review-worktree`, `fix-plan`, `fix-recheck`,
`ci-triage`, `benchmark-*`) reads selected Git diffs, policies, and local
repository metadata. Reports may include filenames, line numbers, rule IDs, and
bounded descriptions, while avoiding printing added source lines for secret
findings. They may still disclose sensitive filenames or task-policy intent to
whoever receives the report. These commands make **no** telemetry or cloud
model calls.

`analyze` runs **only** already-installed external static analyzers you opt in
to (`--analyzers`). It never downloads or installs tools. `semgrep` disables
metrics and network rule downloads and requires a local `--semgrep-config`.
`gitleaks` matches are redacted.

The standalone MCP server (`ai-code-reviewer-mcp`) serves requests over local
stdio and is restricted to `AICODE_REVIEW_ROOT`. Connecting Codex, Claude Code,
Antigravity, or another host is a separate action; **that host's
model/provider** processes repository context under its own policies
independently of the reviewer's read-only MCP server.

## Opt-in model review (`ai-review` and `ai-review-local`)

- `ai-review` sends bounded, chunked diffs, surrounding file excerpts, repo
  guidance (`AGENTS.md` / `CLAUDE.md` / `.ai-code-reviewer.md`), and optional
  external analyzer evidence to the configured provider (`anthropic`,
  `openai-compat`, or `ollama`) **only after** `--confirm-upload` (or
  `--confirm-share-with-local-model` for loopback/Ollama).
- The full diff is checked for detected secret patterns before chunking; any
  match blocks the run (`detected_sensitive_material`) without uploading.
- Non-loopback endpoints require HTTPS; HTTP redirects are denied; proxy use is
  bypassed for loopback hosts.
- `ai-review-local` transmits a bounded diff and optional policy context to
  fixed loopback `127.0.0.1:11434` **only after**
  `--confirm-share-with-local-model`. A loopback Ollama connection does **not**
  guarantee inference is offline; cloud-routed models are possible. Do not send
  proprietary or regulated code to an unverified model.

## Opt-in GitHub PR publishing (`pr-publish`)

`pr-publish` is **dry-run by default** (`api_calls=0`). When explicitly run
with `--publish` and `GITHUB_TOKEN`, it sends a scrubbed sticky summary comment
and fingerprinted inline `COMMENT` review comments to the GitHub API for the
configured repository and PR. The workflow examples in `integrations/github/`
are **not** enabled by default and execute on GitHub-hosted infrastructure
only after an owner explicitly installs them.

## Storage and retention

The reviewer itself does not create a persistent report database. Hosts,
shell redirection, CI runs, GitHub PR comments, and user-selected storage can
retain reports. Raw benchmark outputs live under git-ignored
`benchmarks/results/`.

Before public distribution: complete a legal privacy review; define contact,
retention, and support processes; verify all outbound data flows; and confirm
documentation matches the final shipped functionality.
