# Verification and evidence index

**Checkpoint: 2026-12-22.** Results are scoped to exact commits, platforms and runtimes. Local PASS is not hosted CI PASS.

| Claim / gate | Evidence | Scope | Status |
| --- | --- | --- | --- |
| Full Linux suite — Python 3.12.16 (Git 2.56.1) | 156 tests: 156 passed, 0 skipped, 0 failed at code commit fedb08ccbcc4edcc6ff56d3ac6a7c4d89b06a6f4 | Disposable Git fixtures; `-W error::ResourceWarning`; symlink-boundary test passed | PASS |
| Full Linux baseline — Python 3.12.16 (Git 2.56.1) | 152 tests: 152 passed, 0 skipped, 0 failed at code commit 3d26a08056890c79cdc6feb4c745cecb6071256d | Disposable Git fixtures; `-W error::ResourceWarning`; symlink test passed; `pre-push.example` `sh -n` and disposable-repo hook checks passed | PASS |
| Pinned benchmark fixtures (Linux) | `python3 tools/validate_fixtures.py` on Python 3.12.16 at code commits 3d26a08 and fedb08c | Ten pinned metadata records validated offline; no accuracy scores | PASS — METADATA ONLY |
| SEC001 fix-recheck parity & sanitization hardening | Commit fedb08ccbcc4edcc6ff56d3ac6a7c4d89b06a6f4; `test_provider_token_remains_still_detected_on_recheck`, extended `test_summary_suppresses_untrusted_links_images_and_terminal_controls`, and depth-10,000 recursion tests in `test_agent_review.py`, `test_ollama.py`, `test_experiment.py` | `MORE_SECRETS` included in `MATCH_RULE["SEC001"]`; `_safe_markdown()` strips C1 controls (`127..159`) and `U+2028`/`U+2029`; `RecursionError` sanitized across agent-review, Ollama, and experiment JSON paths | PASS |
| Full Windows suite — Python 3.11.15 | 152 tests: 151 passed, 1 skipped, 0 failed at code commit 3d26a08056890c79cdc6feb4c745cecb6071256d | Historical prior-head matrix; ResourceWarning treated as error; symlink privilege unavailable | HISTORICAL PASS / 1 SKIP |
| Full Windows suite — Python 3.12.10 | 152 tests: 151 passed, 1 skipped, 0 failed at code commit 3d26a08056890c79cdc6feb4c745cecb6071256d | Historical prior-head matrix; ResourceWarning treated as error; symlink privilege unavailable | HISTORICAL PASS / 1 SKIP |
| Full Windows suite — Python 3.14.5 | 152 tests: 151 passed, 1 skipped, 0 failed; run with -W error::ResourceWarning at code commit 3d26a08056890c79cdc6feb4c745cecb6071256d | Historical prior-head matrix; symlink privilege unavailable | HISTORICAL PASS / 1 SKIP |
| Pinned benchmark fixtures (Windows) | tools/validate_fixtures.py on Python 3.11.15, 3.12.10 and 3.14.5 at code commit 3d26a08056890c79cdc6feb4c745cecb6071256d | Ten pinned metadata records validated offline; no accuracy scores | HISTORICAL PASS — METADATA ONLY |
| PR #10 Unicode parser hardening | Original commit 900e64aca67e645b6322fd8e8d046245a1c50f59 cherry-picked into PR #12 as f80782d04d2dac9dbdf9389dbbcfdc236acfefd3 | LF-only patch record parsing; tests cover committed and staged diffs with Unicode separators | INTEGRATED / TESTED |
| Ollama HTTPError response cleanup | Commit 70b25f3f9c19e4473364db182fc816efe3b69b7f; test test_http_error_redirect_is_still_denied_and_closed | Redirect remains denied; response body is closed; Python 3.14 ResourceWarning promoted to error | PASS |
| Bounded Git output streaming | Commit 11227c9d79e8a15b0c407701724f37dba5a7640c; test test_git_output_limit_kills_producer_before_spooling_over_cap | Producer killed when the next chunk would exceed the configured byte cap; temp storage remains within the cap | PASS |
| Deterministic redirect denial tests | Commit f4de8ed0ae9148e15521d08d34b3d35809a22a25; tests test_redirect_handler_rejects_remote_destination and test_post_local_uses_proxyless_no_redirect_opener | Handler refuses remote redirect; opener is proxyless and installs the no-redirect handler; loopback 200 transport remains covered | PASS |
| Static provider-token detection | Commit 6191869af3a87c66e177cfba038c975cf732e052; test_known_provider_tokens_are_flagged_without_echoing_values and test_known_input_secret_blocks_packet_creation | GitHub fine-grained/legacy and OpenAI `sk-` token shapes are flagged; matched source text is withheld; short placeholders are not flagged | PASS |
| MCP nested-JSON resilience | Commit de411eebe6b3bf62cdf5005297e001c9ab326916; test_stdio_rejects_deeply_nested_json_and_keeps_serving | A deeply nested, size-bounded request is rejected safely and the next valid ping is served; parser RecursionError does not terminate the stdio loop | PASS |
| File-based JSON recursion handling | Commit 3d26a08056890c79cdc6feb4c745cecb6071256d; test_deeply_nested_json_files_are_sanitized | Policy, CI-triage and saved-review JSON loaders convert parser recursion failures into bounded CLI errors without tracebacks | PASS |
| Native Codex MCP | Codex CLI 0.166.0 on synthetic disposable Git source | Protocol/location grounding only; no semantic accuracy or approval | HISTORICAL PASS |
| Optional Orbit MCP | Synthetic Codex + Orbit Core 0.31.0 dual-server checkpoint preview and authorized synthetic save/readback | Reviewer does not write Orbit state or approve work | HISTORICAL PASS |
| Native Claude | Claude Code 2.1.307 attempted 2026-11-19; no completed reviewer MCP call | API retries prevented a completed result | NOT VERIFIED |
| Native Antigravity | No verified completed native handshake/tool results | — | NOT RUN |
| Latest GitHub Actions hosted validation | Run #51103692696 for code commit fedb08c (job `157805309841`, `runner_id=0`, empty runner name, 0 steps) | Workflow failed before runner assignment; no hosted test step executed | BLOCKED — OWNER / GITHUB |
| Billing evidence | Run #44273955874 annotation explicitly says recent payments failed OR spending limit needs to be increased | Identifies a billing/spend restriction class, not which subcause; still unresolved on run #51103692696 | OWNER ACTION |
| Release preflight | `python3 tools/release_preflight.py` (at 3d26a08 on Linux) and prior `py -3.12` returned exit 3, status BLOCKED | publishable_version=false, license_selected=false; external gates remain unverified | BLOCKED — OWNER DECISIONS |
| Benchmark scoring / production PR bot / real model quality | No approved scored runs or production integration evidence | Accuracy, false positives, provider cost/privacy and authenticated PR permissions | NOT RUN / NOT VERIFIED |

## Reproducible local commands

- git status --short
- git branch --show-current
- git rev-parse HEAD
- python tools/validate_fixtures.py
- python -m unittest discover -s tests -v
- python tools/release_preflight.py

The current Windows skip is the symlink-boundary test, because the connected Windows test user lacks symlink creation permission. The ten fixture checks validate pinned metadata only, not review accuracy. The Ollama adapter was tested with fake transports and a local fake HTTP server, not a trusted real model.

## Hosted CI recovery

The latest run has no runner or steps, so do not change application code or workflow permissions to treat it as a test failure. Owner must inspect GitHub Billing & plans, payment status, Actions usage and spending limits. After the owner confirms the restriction is resolved, rerun the existing workflow and verify runner ID, executed steps, logs, fixture validator and full suite. See ACTIONS_RUNNER_RECOVERY.md and issue #1.

## Release gate

The project remains private and unreleased. The development version and license are not finalized. Native host acceptance, Linux/macOS validation, model-quality scoring, independent security/privacy review, authenticated PR integration and owner signoff remain open. See RELEASE_CHECKLIST.md.
