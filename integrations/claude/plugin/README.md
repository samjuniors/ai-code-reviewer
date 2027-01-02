# AI Code Reviewer — Claude Code plugin bundle (draft)

**Status: private pre-release prototype (`0.1.0.dev0`).** No public license has been selected. On Claude Code `2.1.358` (Windows), `claude plugin validate --strict` passes and the plugin loads with both skills, both agents and all 8 MCP tools, and full `/ai-code-reviewer:review` runs (Finder, Verifier, Grounder) complete with Sonnet 5.6 and Opus 5.6. Grounding is limited to diffs of 60,000 characters and refuses diffs that contain detected secrets.

## What this bundles

- `.claude-plugin/plugin.json` — plugin manifest (`name`: `ai-code-reviewer`, `userConfig.python_executable` defaulting to `python3`).
- `.mcp.json` — launches the standalone read-only MCP stdio server (`python3 -m reviewer.mcp_server`) scoped to `${CLAUDE_PROJECT_DIR}`.
- `agents/finder.md` — isolated read-only **Stage 1 (Finder)** subagent inspecting diffs, surrounding callers/tests, and repo guidance (`AGENTS.md` / `CLAUDE.md`).
- `agents/verifier.md` — isolated read-only **Stage 2 (Verifier / Falsifier)** subagent that tries to disprove candidate findings and drops false positives.
- `skills/review/SKILL.md` — **`/ai-code-reviewer:review`** command orchestrating **Finder → Verifier → Grounder** (zero extra API key needed inside Claude Code).
- `skills/ai-code-review/SKILL.md` — portable static review, CI-triage, fix-plan, and fix-recheck workflow instructions.

## Prerequisites

Install the Python package into the interpreter you will configure (only after reviewing the checkout and approving environment changes):

```sh
python3 -m pip install --no-deps -e .
```

On Windows, `python3` is often only a Microsoft Store shortcut and the MCP server then fails to start: set the plugin's `python_executable` option to `python` (or a full interpreter path).

The MCP server exposes **8 read-only MCP tools** (`code_review_static`, `code_review_plan_ai`, `code_review_validate_agent_findings`, `code_review_orbit_gate`, `code_review_worktree`, `code_review_fix_plan`, `code_review_fix_recheck`, `code_review_ci_triage`). It does **not** invoke LLMs, upload source code, edit files, run project tests, write Orbit state, or approve merges.

## Local validation and testing (manual, no marketplace required)

From the repository root, using a local Claude Code CLI (v2.1.281+ for MCP checks inside `claude plugin validate`):

```sh
claude plugin validate ./integrations/claude/plugin
claude --plugin-dir ./integrations/claude/plugin
```

Inside the session:

1. Run `/mcp` and confirm `plugin:ai-code-reviewer:ai-code-reviewer` connects and lists 8 tools (approve the project server if prompted).
2. Run `/ai-code-reviewer:review` on a disposable synthetic Git repository to execute **Finder → Verifier → Grounder** with isolated read-only subagents.
3. Confirm `AICODE_REVIEW_ROOT` scopes MCP access to your target project directory only.

## Standalone terminal CLI (like CodeRabbit CLI)

Outside Claude Code, the same two-stage **Finder → Verifier → Grounder** pipeline runs directly via BYOK (`anthropic`, `openai-compat`, or local `ollama`):

```sh
# Metadata-only dry run (zero model calls, zero source uploaded)
ai-code-reviewer ai-review --repo . --scope worktree --provider anthropic --model claude-sonnet-4-5 --plan

# Live review (requires explicit --confirm-upload and ANTHROPIC_API_KEY)
export ANTHROPIC_API_KEY="..."
ai-code-reviewer ai-review --repo . --scope commit --base main --head HEAD \
  --provider anthropic --model claude-sonnet-4-5 --confirm-upload

# Optional Phase 2 external analyzer wrappers (no AI call; never installs tools)
ai-code-reviewer analyze --repo . --scope worktree --analyzers ruff,bandit,gitleaks
ai-code-reviewer ai-review --repo . --scope worktree --provider anthropic --model claude-sonnet-4-5 \
  --analyzers auto --plan
```

## Security and privacy notes

- This plugin does **not** auto-install packages, Git hooks, or GitHub Actions workflows.
- Both plugin subagents set `disallowedTools: Write, Edit, NotebookEdit`.
- `userConfig.python_executable` defaults to `python3`; if your package is installed in a virtualenv, configure the full path to that virtualenv's Python binary instead of installing globally.
- Zero findings is **not** a clean semantic review or approval to merge.
- External BYOK calls via the standalone CLI require explicit `--confirm-upload` (local Ollama requires `--confirm-share-with-local-model`).
- Repo-config external analyzers (`mypy`, `eslint`, `tsc`, `go_vet`) are skipped unless `--allow-repo-tools` is explicitly passed; `semgrep` requires a local `--semgrep-config` (network rule downloads are disabled).
