# Claude Code — project continuity

**Begin with [AGENTS.md](AGENTS.md) and [docs/HANDOFF.md](docs/HANDOFF.md).**
The canonical checkpoint is [docs/HANDOFF_STATE.json](docs/HANDOFF_STATE.json); verify all branch refs live before working. These documents are also used by ChatGPT and other agents.

## Initial Claude Code session

- Open this repository on the approved machine or in an authorized development checkout. Run `git status --short`, `git branch --show-current`, `git rev-parse HEAD`, and `git log -5 --oneline --decorate`. Never assume the last conversation's branch is current.
- The newest reviewed feature line was **draft PR #12** (`feat/reviewer-agent-evidence`), with docs at `be720885b327eea92145571d7f012a3a92b98152`; this docs-only handoff branch descends from it. Draft PR #10 subsequently advanced independently and now **diverges**; inspect and reconcile, do not blindly cherry-pick/merge or reset.
- Read `docs/VERIFICATION.md` before reusing any test claim. Hosted GitHub Actions are not green; account billing/spend-limit scheduling is the known blocker.
- The *reviewer* Claude MCP setup example at `integrations/claude/.mcp.json.example` is optional for dogfooding the product; it is not necessary to develop the source. Do not install that MCP or upload code without owner approval.
- Preferred first bounded task: audit the one-commit PR #10 divergence against PR #12 and report a conflict-safe integration plan and exact tests. Follow with permitted implementation on a separate draft branch.

## Safe local development commands

```sh
python tools/validate_fixtures.py
python -m unittest discover -s tests -v
python tools/release_preflight.py
```

These run local checks; last known results are **historical**, not proof they pass in your checkout. Run with disposable fixtures and in a permitted environment. Release preflight is expected to block publication due to development version/licensing.

## Closing a Claude session

Follow the checkpoint protocol in `docs/CHECKPOINT_PROTOCOL.md`. Include commit SHA, branch, PR stack, tested platform/commands/results, untested areas, decisions, blockers, exact next step and any allowed handoff message. Update the same repository checkpoint files that ChatGPT will read on return. **No model memory is a substitute for Git.**
