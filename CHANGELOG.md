# Changelog

All notable changes to `samjuniors-ai-code-reviewer` are documented here.
The project follows Semantic Versioning once `0.1.0` is tagged.

## Unreleased (`0.1.0.dev0`)

Pre-release development checkpoint. No public license has been selected and no
stable release has been tagged yet.

### Added
- **Local static review CLI (`review`, `review-worktree`)**: deterministic
  read-only checks on committed diffs and staged/unstaged tracked changes,
  explicit JSON task-scope policy (`POL001`/`POL002`), and high-severity gate
  exit code `3`.
- **Read-only MCP server (`ai-code-reviewer-mcp`)**: 8 read-only stdio tools
  scoped to `AICODE_REVIEW_ROOT` with symlink/path-escape denial, bounded JSON
  parsing, and canonical root resolution across Linux, Windows, and macOS.
- **Host-authored finding grounding (`code_review_validate_agent_findings`)**:
  verifies immutable base/head SHAs, diff SHA-256, and added-line grounding for
  diffs up to `60,000` characters, returning explicit block reason codes.
- **Two-stage BYOK AI review (`ai-review`)**: Finder → Verifier → Grounder
  pipeline supporting `anthropic`, `openai-compat`, and `ollama`, chunked
  per-file diff review (`--max-chunks`, default `8`), pre-upload secret
  blocking, explicit `--confirm-upload` / `--confirm-share-with-local-model`
  consent gates, HTTPS enforcement, redirect denial, and `16,000`-token default
  external output limit for reasoning models.
- **Opt-in external static analyzers (`analyze` / `--analyzers`)**: zero-install
  wrappers for `ruff`, `mypy`, `bandit`, `semgrep`, `gitleaks`, `eslint`, `tsc`,
  and `go_vet` with `shell=False`, timeouts, bounded output, `in_diff` line
  tagging, `gitleaks` redaction, offline local-config `semgrep`, and
  `--allow-repo-tools` trust gating.
- **GitHub PR publisher (`pr-publish`)**: dry-run by default; sticky summary
  comment + fingerprinted inline deduplication, strictly `COMMENT`-only
  reviews, secret scrubbing, and fork-safe workflow example
  (`integrations/github/pr-ai-review.yml.example`).
- **Claude Code plugin bundle (`integrations/claude/plugin/`)**:
  `/ai-code-reviewer:review` skill with isolated read-only `finder`/`verifier`
  subagents and `.mcp.json` launching the 8-tool MCP server.
- **Offline ReviewBench harness (`benchmark-init`, `benchmark-controls`,
  `benchmark-score`)**: 10 pinned ReviewBench cases (`V01`–`V10`), 5 synthetic
  clean controls (`C01`–`C05`), strict schema/SHA/secret validation, and blind
  scorecard computation.
- **Fix planning, recheck, CI triage, and pre-push/PR examples**: read-only
  helpers without autonomous edits or test execution.

### Fixed
- Stripped local config paths from `semgrep` rule IDs.
- Raised external AI output token limit to `16,000` and sent
  `max_completion_tokens` without `temperature` to `api.openai.com`.
- Raised default MCP/CLI grounding diff budget from `16,000` to `60,000`
  characters and exposed block reason codes instead of opaque failures.
- Corrected clean control `C04`, which had rejected valid paths under a
  filesystem root.
- Included Claude plugin manifest JSON files in `MANIFEST.in` and enforced
  plugin version parity in `tools/release_preflight.py`.
- Handled UTF-8 BOMs in `_read_review_file()`, non-UTF-8 POSIX filenames,
  deeply nested JSON recursion bounds, loopback proxy bypass in `github_pr.py`,
  and cross-platform MCP root canonicalization.

### Verified
- Cross-platform GitHub Actions matrix (Linux Python `3.11`–`3.14`, Windows
  `3.12`, macOS `3.12`) with `-W error::ResourceWarning` and Node 24-pinned
  actions.
- All 8 external analyzers tested live on Windows against planted defects.
- Live `pr-publish --publish` tested on a private disposable GitHub PR.
- Live Claude Code `2.1.358` `/ai-code-reviewer:review` runs completed with
  Sonnet 5.6 and Opus 5.6.
- First ReviewBench pilot scores recorded in `docs/EVALUATION.md` (small, not
  blinded, not human-confirmed).

### Known Limitations
- No public license or stable `0.1.0` version selected yet (`release_preflight`
  intentionally exits `3`).
- Diffs larger than `60,000` characters are refused by grounding
  (`diff_exceeds_budget`).
- `openai.com` and Anthropic provider-limit tweaks are offline-tested only.
- Claude `V05`–`V10`, `gemini-4-helium` clean controls / `V05`–`V10`
  (`C01`–`C03` returned `ERROR`/timeout on 2027-01-02), GPT API, Gemini Pro,
  and CodeRabbit remain unscored.
- On Windows, set Claude plugin `userConfig.python_executable` to `python` (or
  a venv path) if `python3` resolves to the Microsoft Store stub.
- Static/grounded findings are evidence only and never authorize merging.
