# AI Code Reviewer — Claude Code plugin bundle (draft)

**Status: private pre-release prototype (`0.1.0.dev0`).** No public license has been selected, and native `claude plugin validate` / interactive Claude Code plugin loading has **not yet been verified** on a host with the `claude` CLI installed.

## What this bundles

- `.claude-plugin/plugin.json` — plugin manifest (`name`: `ai-code-reviewer`, `userConfig.python_executable` defaulting to `python3`).
- `.mcp.json` — launches the standalone read-only MCP stdio server (`python3 -m reviewer.mcp_server`) scoped to `${CLAUDE_PROJECT_DIR}`.
- `skills/ai-code-review/SKILL.md` — portable review, CI-triage, fix-plan, and fix-recheck workflow instructions.

## Prerequisites

Install the Python package into the interpreter you will configure (only after reviewing the checkout and approving environment changes):

```sh
python3 -m pip install --no-deps -e .
```

The plugin exposes **8 read-only MCP tools** (`code_review_static`, `code_review_plan_ai`, `code_review_validate_agent_findings`, `code_review_orbit_gate`, `code_review_worktree`, `code_review_fix_plan`, `code_review_fix_recheck`, `code_review_ci_triage`). It does **not** invoke LLMs, upload source code, edit files, run project tests, write Orbit state, or approve merges.

## Local validation and testing (manual, no marketplace required)

From the repository root, using a local Claude Code CLI (v2.1.281+ for MCP checks inside `claude plugin validate`):

```sh
claude plugin validate ./integrations/claude/plugin
claude --plugin-dir ./integrations/claude/plugin
```

Inside the session:

1. Run `/mcp` and confirm `plugin:ai-code-reviewer:ai-code-reviewer` connects and lists 8 tools (approve the project server if prompted).
2. Confirm `AICODE_REVIEW_ROOT` scopes access to your target project directory only.
3. Run the skill on a disposable synthetic Git repository before enabling it on any real codebase.

## Security and privacy notes

- This plugin does **not** auto-install packages, Git hooks, or GitHub Actions workflows.
- `userConfig.python_executable` defaults to `python3`; if your package is installed in a virtualenv, configure the full path to that virtualenv's Python binary instead of installing globally.
- Zero static findings is **not** a clean semantic review or approval to merge.
- Optional model-based review (`ai-code-reviewer ai-review-local`) is **not** exposed through this plugin's MCP server and requires separate explicit consent.
