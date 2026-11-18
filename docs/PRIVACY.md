# Data handling and privacy boundaries (pre-release)

This describes **current source behavior**, not a legal privacy policy for a
hosted service. No hosted service is offered by this repository.

## Local static mode

The CLI reads selected Git diffs, policies and local repository metadata.
Static reports may include filenames, line numbers, rule IDs and bounded
descriptions but avoid printing the added source line for secret findings.
They may still disclose sensitive filenames or task-policy intent to whoever
receives the report. The reviewer has no built-in telemetry or cloud model
calls in these static operations.

The standalone MCP server serves requests over local stdio and is restricted
to the explicitly configured `AICODE_REVIEW_ROOT`. Connecting Codex, Claude,
Antigravity or another host is a separate action; **that host's model/provider**
may process repository context under its own policies independently of the
reviewer's read-only MCP server.

## Opt-in model review

`ai-review-local` transmits a bounded diff and optional policy context to an
Ollama-compatible endpoint on fixed loopback `127.0.0.1:11434` **only after**
the user supplies `--confirm-share-with-local-model`. The adapter blocks
proxy use and redirects. It does **not** prove that the Ollama model provider
itself runs offline; cloud-routed models are possible. Do not send proprietary
or regulated code to an unverified model.

A hosted-model adapter, external privacy commitments, customer-account
processing, data deletion controls and retention policy are **not implemented**.

## Storage and CI

The reviewer itself does not create a persistent report database. Hosts,
shell redirection, CI runs and user-selected storage can retain reports.
The GitHub PR workflow is currently an **unenabled example** and would execute
on GitHub-hosted infrastructure only after an owner explicitly enables it.
Fixture metadata uses public pinned commits, but fixtures are not accuracy
benchmarks until reviewed and scored.

Before public distribution: get a legal privacy review; define contact,
retention and support processes; test all outbound data flows; and ensure
documentation matches the final shipped functionality.
