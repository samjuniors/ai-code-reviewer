# Use AI Code Reviewer with Orbit, Codex, Claude Code or Antigravity

> **Development-agent handoff vs product MCP:** The documents [AGENTS.md](../AGENTS.md), [CLAUDE.md](../CLAUDE.md) and [HANDOFF.md](../docs/HANDOFF.md) preserve work between ChatGPT and Claude Code. The MCP configurations **below** are for dogfooding the reviewer tool in a coding host; they are optional and do not automatically restore agent memory or authorize model uploads.

**Development-stage, manual setup only.** A disposable Windows Codex session
has successfully invoked reviewer MCP tools; a synthetic Codex + Orbit
Core v0.31.0 session also passed a preview/checkpoint readback. This is not
production-host or Claude/Antigravity acceptance. Host configurations were
temporary and no permanent MCP installation was made. The same review
engine works without Orbit; Orbit is an optional coordinator.

## 0. Install locally only when authorized

Prerequisites: Python 3.11+, Git, this repository checked out at a reviewed
commit. From the checkout, in an isolated environment you control:

```sh
python -m pip install --no-deps -e .
# POSIX (change to your approved project root):
AICODE_REVIEW_ROOT=/ABS/PATH/PROJECT python -m reviewer.mcp_server
```

On Windows PowerShell, set the allowed root before launching: 

```powershell
$env:AICODE_REVIEW_ROOT = 'C:\\PATH\\TO\\PROJECT'
python -m reviewer.mcp_server
```

The second command starts an **MCP stdio** server and appears silent because it
waits for an MCP client. Stop it with Ctrl+C, then configure a client below.
The package build tool (setuptools) may need installation via pip; review and
approve this environment change first. Never install directly from an
unreviewed repository or floating tag.

If installing is undesirable, use the CLI from the reviewer checkout by running
`python -m reviewer review --repo PROJECT --base BASE --head HEAD`. Host
integration requires the interpreter to import the `reviewer` package (an
explicit, reviewable install or an appropriate Python module path).

## 1. Scope repository permissions

At MCP server startup the allowed project is **only** the resolved directory
named by the required `AICODE_REVIEW_ROOT`; if unset the MCP server refuses to start.
All tool paths and optional policy files must resolve inside that directory.
A symlink escaping the root is rejected. Start a **separate server for each
project** rather than allowing access to your whole home folder.

The server exposes eight read-only tools:

| Tool | Result |
| --- | --- |
| `code_review_static` | Deterministic local static findings for a committed Git diff |
| `code_review_plan_ai` | Metadata-only plan; no model call or code upload |
| `code_review_validate_agent_findings` | Ground externally authored review hypotheses to immutable diff lines; never approve |
| `code_review_orbit_gate` | Evidence packet for Orbit, never approval or ledger writes |
| `code_review_worktree` | Inspect staged/unstaged/combined tracked changes before commit |
| `code_review_fix_plan` | Prepare scoped fix tasks and bounded retry gate |
| `code_review_fix_recheck` | Recheck known static patterns at a descendant fix commit |
| `code_review_ci_triage` | Diagnose caller-supplied CI evidence; no provider API call or rerun |

None of the tools runs repository code, makes model/API calls, installs tools,
changes files or marks Orbit task reviews accepted. Zero static findings is
**NOT** equivalent to a clean semantic review.

## 2. Codex

After installing the reviewer in the Python interpreter you choose, edit the
example [Codex config](codex/config.toml.example) and add its server entry
to `~/.codex/config.toml`. Replace all absolute path placeholders and scope it
to your active project. Restart Codex, then verify:

```sh
codex mcp list
```

For a skill-based workflow, copy
`skills/ai-code-review/SKILL.md` into the target project's
`.agents/skills/ai-code-review/SKILL.md`. The skill is **optional**; the
MCP tools work without it.

Source: [Codex MCP and customization documentation](https://developers.openai.com/learn/docs-mcp).

## 3. Claude Code

From your trusted project, either review and adapt
[`integrations/claude/.mcp.json.example`](claude/.mcp.json.example) into your
project's `.mcp.json`, or add a stdio server explicitly:

```sh
claude mcp add --transport stdio --scope project --env AICODE_REVIEW_ROOT=/ABS/PATH/PROJECT ai-code-reviewer -- /ABS/PATH/TO/python -m reviewer.mcp_server
claude mcp list
```

In Claude Code use `/mcp` and **approve the project server** if asked.
Project-scope installations aren't self-approved just because a config file
exists. For a reusable skill, copy the portable
`skills/ai-code-review/SKILL.md` to the target project's
`.claude/skills/ai-code-review/SKILL.md`. Do not overwrite existing
`.mcp.json` or skill files without inspecting them.

Alternatively, a draft **Claude Code plugin bundle** that packages
`.claude-plugin/plugin.json`, `.mcp.json`, and `skills/ai-code-review/SKILL.md`
lives at [`integrations/claude/plugin/`](claude/plugin/README.md). Validate and
test it manually with `claude plugin validate ./integrations/claude/plugin` and
`claude --plugin-dir ./integrations/claude/plugin` after installing this
package into the configured Python interpreter (native Claude Code plugin load
is **not yet verified**).

Source: [Claude Code MCP documentation](https://code.claude.com/docs/en/mcp).

## 4. Antigravity

Edit [the Antigravity local stdio example](antigravity/mcp_config.json.example)
with an approved Python executable and project path. Merge only its
`mcpServers.ai-code-reviewer` entry into your target project's
`.agents/mcp_config.json`, or into the chosen Antigravity user MCP configuration.
Do **not** replace the existing file, which can contain other MCP servers.
Use Antigravity's MCP manager to reload and confirm connected status.

Antigravity 2.0, the CLI and IDE have different installation surfaces.
The documented root shape uses a `mcpServers` map and a local `command`/`args`
definition. Only a real host connection can establish that a specific edition
works.

Source: [Google Antigravity MCP guide](https://antigravity.google/docs/mcp).

## 5. Orbit (optional)

See [Orbit handoff instructions](orbit/ORBIT_REVIEW.md). Register **both**
Orbit Core's own MCP server and the independent reviewer MCP in the same
coding agent. Orbit remains the planning/review coordinator; the reviewer
provides a standardized read-only `orbit-review-evidence-v1` report.
The host may use Orbit's actual task/checkpoint tools to record that
evidence after approval. The reviewer itself cannot change Orbit state.

**Do not install the reviewer inside Orbit Core**, and do not copy its
implementation into Orbit's repository. This is an optional integration.

## 6. Optional model-based review

The MCP tools above are deliberately static/metadata-only. To try a
model-assisted review, use the separately authorized local CLI:

```sh
ai-code-reviewer ai-review-local --repo /ABS/PATH/PROJECT --base BASE --head HEAD --model TRUSTED_LOCAL_MODEL --mode single --confirm-share-with-local-model
```

Review the actual model's local-versus-cloud behavior first. An Ollama
loopback API is **not proof** the model has no cloud connection.
There is no approved hosted-model adapter, automatic agent spawning,
unattended model-call permission or benchmark result here.

## 7. Coding-agent repair and CI workflow

Use [the repair/CI guide](../docs/REPAIR_AND_CI.md). A host agent may request
`code_review_worktree` while coding, `code_review_fix_plan` after static
findings, and `code_review_fix_recheck` after the agent's separately approved
patch and tests. For CI errors, call `code_review_ci_triage` with supplied
provider evidence. The reviewer never runs tests or edits files. A zero-warning
report or a disappeared pattern is **not** an approval to push or merge.

## 8. Portability and acceptance

Any host with a trusted terminal can run the standalone CLI; an MCP-capable
host can use the same stdio server. This is a **design compatibility claim**,
not a claim of passed native integration tests in every host.

Before a release, record the host version, exact server executable, tool
discovery, denied/successful calls, behavior under permission prompts,
symlink/path escape tests and actual task-gate readback. See
[real-host acceptance issue #3](https://github.com/samjuniors/-ai-code-reviewer/issues/3)
and [GitHub Actions issue #1](https://github.com/samjuniors/-ai-code-reviewer/issues/1).

## Optional Git pre-push and GitHub PR review (v0.3 draft)

The CLI adds `pre-push-check` (reads Git's four-field ref update lines from stdin and enforces a bounded local **static** severity gate) and `pr-check` (renders sanitized, read-only PR warnings and summary). The [pre-push hook sample](git-hooks/pre-push.example) and [GitHub Actions workflow example](github/pr-review.yml.example) **do not install themselves**. For a brand-new remote branch, explicitly set an approved `AICODE_PUSH_BASE` SHA; it does not infer a comparison point.

Read the [setup and security caveats](../docs/PUSH_AND_PR.md). The static PR workflow has no write permissions, comments, automatic fixes or model calls. These features are also standalone and do not require Orbit.

For **opt-in AI PR review comments** (Phase 3), see [`github/pr-ai-review.yml.example`](github/pr-ai-review.yml.example) and the `pr-publish` CLI subcommand (dry-run by default; requires `--publish` and `GITHUB_TOKEN`). It skips fork PRs, keeps `pull_request` (never `pull_request_target`), updates **one sticky summary comment**, deduplicates inline comments via fingerprint markers, and only ever submits `event: "COMMENT"`. It is **not** installed automatically and has not yet been tested against a live GitHub PR.
