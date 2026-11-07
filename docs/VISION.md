# Product vision — proposal, not an approved specification

## Problem
Developers receiving large AI-generated changes struggle to confirm what was actually implemented, identify risky cross-file interactions and tell credible findings from plausible false alarms.

## Hypothesis
An independent reviewer that relates a diff to the *requested task*, separates conjectures from verified evidence, and rechecks fixes could save significant human review time.

## Candidate users
- Solo developers and small AI-native teams using coding agents.
- Open-source maintainers evaluating AI-written pull requests.
- Teams that value verifiable, low-noise findings more than broad stylistic commentary.

## Product boundaries
- Standalone product and repository; no dependency on Orbit Core, Aro, or a specific coding agent.
- Local CLI first; GitHub Action later; hosted service and dashboard only after unit economics and demand validation.
- Portable model interface is a possibility, **not** a differentiator by itself.
- No unsupervised code execution, auto-merge or mandatory hosted inference.

## Intended principles
1. Evidence before certainty: identify hypotheses, static reasoning and reproduced failures differently.
2. Minimal noise: prioritize correctness, security, reliability and task-intent mismatches.
3. Change-scoped access: track exactly what repository context is read and sent to a model.
4. Human approval for writes, installs, network access and costly review runs.
5. Fix closure: review the fix against the original finding rather than accepting an agent's claim.
6. Honest benchmarking: compare pinned sources and reveal cost, misses and uncertainty.

## Decision required
Test whether evidence-backed, task-intent review creates a measurable improvement over established tools. If not, refine or abandon the standalone product idea.
