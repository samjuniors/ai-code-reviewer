# Orbit planning / agent handoff

**Project:** Independent AI Code Reviewer (working title).
**Stage:** Research / competitive validation. **Authorization:** Documentation and benchmark metadata scaffolding only. No reviewer execution or implementation approved by this setup.

## Sources of truth
- **GitHub:** versioned source, fixture metadata, tests and CI. Repository currently `samjuniors/-ai-code-reviewer` (leading hyphen in actual name).
- **Notion:** product research, decisions and validated learning ([research](https://app.notion.com/p/4114f681d4888170856ec07c7524e88c), [pilot study](https://app.notion.com/p/4114f681d488812493a0c93a83150487)).
- **Orbit:** optional planning, requirements and agent handoff; no persistent/runtime evidence was obtained from Orbit in this setup.
- **Task tracking:** optional later, after scope is approved; do not create duplicate status ledgers.

## Next bounded agent mission
1. Read `docs/EVALUATION.md`, `benchmarks/cases.json`, current CI and Notion study.
2. Confirm fixture integrity and reproduce metadata checks on a clean checkout.
3. Audit baseline reviewer availability and pricing before running anything costly.
4. Prepare a side-by-side pilot harness proposal, with immutable git snapshots and no secret leakage.
5. Return a status matrix: `READY`, `BLOCKED`, `NOT_RUN`, actual evidence.
6. Stop for owner authorization before installing reviewer binaries, sending code to hosted models, executing untrusted code or incurring costs.

## Acceptance
- No claims of review performance without actual baseline runs.
- No unapproved code/security installations, outbound code transfers or payments.
- Reporting preserves exact SHA and source links; a drifted live PR must not change the fixture.
