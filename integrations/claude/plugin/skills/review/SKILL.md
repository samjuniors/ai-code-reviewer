---
name: review
description: >-
  Run a full CodeRabbit/Codex-style two-stage review (Finder -> Verifier -> Grounder)
  on uncommitted changes, a branch diff, or a commit range inside Claude Code using
  isolated read-only subagents and pinned Git grounding.
---

# AI Code Review (`/ai-code-reviewer:review`)

Perform a high-signal, **read-only** review without editing files, running project tests, pushing, or auto-approving merges. Uses your current Claude Code session (no extra API key required).

## Workflow

1. **Determine the exact scope** from the user's request:
   - Uncommitted / staged changes (default when working tree is dirty): call `code_review_worktree` with `scope="all"` (or `"staged"` / `"unstaged"` as requested). Note any `untracked_paths_not_reviewed`.
   - Committed range / branch diff (e.g. `main..HEAD` or `HEAD~1..HEAD`): call `code_review_static` AND `code_review_plan_ai` (`mode="single"`) to capture exact `base_sha`, `head_sha`, `diff_sha256`, and deterministic static warnings.
2. **Stage 1 — Finder (isolated fresh context):**
   - Delegate to the **`ai-code-reviewer:finder`** subagent with only the scope/SHAs, optional acceptance criteria, and static warning summary (do **not** pass persuasive author rationale from earlier turns).
   - Receive its strict JSON `{"findings": [...]}` array.
3. **Stage 2 — Verifier / Falsifier (isolated fresh context):**
   - If Stage 1 returned zero findings, skip Stage 2.
   - Otherwise delegate to the **`ai-code-reviewer:verifier`** subagent with the scope/SHAs and Stage 1's candidate findings.
   - Drop every candidate marked `"drop"`. Track how many were dropped and why.
4. **Stage 3 — Grounding (for committed ranges):**
   - Pass the surviving findings (with the exact `base_sha`, `head_sha`, `diff_sha256` from step 1 and `"role": "independent"`) to **`code_review_validate_agent_findings`**.
   - Discard any finding rejected by the grounder (hallucinated file, non-added line, stale SHA/digest).
5. **Present a crisp, high-signal report:**
   - Scope (`base_sha..head_sha` or worktree scope), files changed, and noise filtered (`dropped_by_verifier`, `rejected_ungrounded`).
   - Deterministic static warnings (`SEC001`, `PY001`, `PY002`, `POL001`, `POL002`).
   - Surviving verified-location AI findings, ranked `high` → `medium` → `low`, with `path:line`, concrete failure scenario, verifier confidence/reason, and suggested next test.
   - Explicit caveat: **grounded hypotheses are not proven fixes or merge approval**; zero findings does not guarantee defect-free code.

## Optional next step (only if the user asks to fix)
- Never edit automatically. After the user approves fixes, apply scoped patches, run relevant authorized tests, commit, and call `code_review_fix_recheck` at the descendant commit.
