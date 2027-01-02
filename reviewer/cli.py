"""Read-only CLI for committed Git diffs and explicit task-scope policies."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from typing import Any
from .engine import review
from .experiment import ExperimentBlocked, prepare_packet, run_experiment
from .agent_review import AgentReviewError, validate_agent_findings
from .ollama import LocalOllamaBackend, OllamaError
from .gitdiff import GitReviewError, MAX_DIFF_BYTES
from .policy import PolicyError, load_policy
from .ci_recovery import diagnose_ci_file
from .fix_cycle import FixCycleError, plan_repairs, recheck_fixes
from .worktree import review_worktree
from .prepush import PushGuardError, check_push, MAX_INPUT_CHARS
from .pr_checks import summarize, annotations, append_summary
from .context_builder import build_review_chunks, build_review_context, read_diff_identity
from .analyzers import AnalyzerError, format_analyzer_markdown, parse_analyzer_selection, run_analyzers
from .github_pr import GitHubPRClient, GitHubPublishError, publish_pr_review
from .providers import ProviderError, build_provider
from .ai_reviewer import format_ai_review_markdown, run_ai_review, run_chunked_ai_review
from .benchmark import (
    BenchmarkError,
    evaluate_benchmark,
    format_scorecard_markdown,
    init_result_skeletons,
    load_json_bounded,
    load_result_records,
    run_static_controls,
)

def _utf8_safe(text: str) -> str:
    return "".join("\ufffd" if 0xD800 <= ord(ch) <= 0xDFFF else ch for ch in text)


def markdown(report: dict[str, Any]) -> str:
    lines = ["# Local review (static checks only)", "",
             f"Commits: {report['base_sha'][:12]} -> {report['head_sha'][:12]}",
             f"Changed paths: {len(report['changed_paths'])}; findings: {len(report['findings'])}", ""]
    if not report["findings"]:
        lines.append("No configured static rules triggered. **This is not a clean-code guarantee.**")
    for finding in report["findings"]:
        where = _utf8_safe(finding["path"] or "task policy")
        if finding["line"] is not None:
            where += f":{finding['line']}"
        lines.extend([f"## {finding['severity'].upper()} — {finding['rule_id']}",
                      f"- {_utf8_safe(finding['summary'])}",
                      f"- Location: {where}",
                      f"- Evidence: {_utf8_safe(finding['evidence'])}",
                      f"- Status: {finding['verification_status']}", ""])
    if report["acceptance_criteria"]:
        lines.append("## Declared acceptance criteria — NOT VERIFIED")
        for item in report["acceptance_criteria"]:
            lines.append(f"- {_utf8_safe(item.replace(chr(10), ' ').replace(chr(13), ' '))}")
        lines.append("")
    lines.extend(["## Limitations", *[f"- {c}" for c in report["caveats"]]])
    return "\n".join(lines)

def _read_review_file(path: Path, max_bytes: int = 65_536) -> dict[str, Any]:
    try:
        if not path.is_file() or path.stat().st_size > max_bytes:
            raise ValueError("INVALID_REVIEW_FILE")
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        raise ValueError("INVALID_REVIEW_FILE") from None
    if not isinstance(data, dict):
        raise ValueError("INVALID_REVIEW_REPORT")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only Git commit reviewer; no AI service or project-code execution")
    sub = parser.add_subparsers(dest="command", required=True)
    rev = sub.add_parser("review", help="review committed changes (base..head)")
    rev.add_argument("--repo", type=Path, default=Path("."))
    rev.add_argument("--base", default="HEAD~1")
    rev.add_argument("--head", default="HEAD")
    rev.add_argument("--policy", type=Path, help="optional explicit task policy JSON")
    rev.add_argument("--format", choices=("markdown", "json"), default="markdown")
    rev.add_argument("--max-diff-bytes", type=int, default=500_000)
    rev.add_argument("--fail-on", choices=("none", "high", "medium"), default="none")
    plan = sub.add_parser("plan-ai", help="offline AI experiment metadata; no model or source upload")
    plan.add_argument("--repo", type=Path, default=Path("."))
    plan.add_argument("--base", default="HEAD~1")
    plan.add_argument("--head", default="HEAD")
    plan.add_argument("--policy", type=Path, help="explicit task acceptance criteria JSON")
    plan.add_argument("--mode", choices=("single", "paired"), default="paired")
    plan.add_argument("--max-input-chars", type=int, default=16_000)
    live = sub.add_parser("ai-review-local", help="send diff to your explicitly approved local Ollama model")
    live.add_argument("--repo", type=Path, default=Path("."))
    live.add_argument("--base", default="HEAD~1")
    live.add_argument("--head", default="HEAD")
    live.add_argument("--policy", type=Path)
    live.add_argument("--model", required=True, help="installed Ollama model; cloud-routed models are not private")
    live.add_argument("--mode", choices=("single", "paired"), default="single")
    live.add_argument("--max-input-chars", type=int, default=16_000)
    live.add_argument("--max-output-chars", type=int, default=12_000)
    live.add_argument("--timeout", type=int, default=45)
    live.add_argument("--confirm-share-with-local-model", action="store_true",
                      help="explicitly approve sending selected code to locally configured Ollama")
    host_review = sub.add_parser("validate-agent-findings",
                                 help="ground host-supplied hypotheses to exact Git diff lines (no model call)")
    host_review.add_argument("--repo", type=Path, default=Path("."))
    host_review.add_argument("--base", required=True)
    host_review.add_argument("--head", required=True)
    host_review.add_argument("--agent-report", type=Path, required=True)
    host_review.add_argument("--policy", type=Path)
    host_review.add_argument("--max-input-chars", type=int, default=60_000)
    triage = sub.add_parser("ci-triage", help="classify a bounded local CI JSON record (never execute fixes)")
    triage.add_argument("--input", type=Path, required=True)
    fix = sub.add_parser("fix-plan", help="generate bounded, unapproved coding-agent repair tasks")
    fix.add_argument("--review", type=Path, required=True)
    fix.add_argument("--attempt", type=int, default=0)
    fix.add_argument("--max-attempts", type=int, default=2)
    recheck = sub.add_parser("fix-recheck", help="recheck known static patterns after a fix commit")
    recheck.add_argument("--review", type=Path, required=True)
    recheck.add_argument("--repo", type=Path, default=Path("."))
    recheck.add_argument("--new-head", default="HEAD")
    recheck.add_argument("--behavior-evidence", type=Path, help="optional JSON object with caller-reported checks")
    dirty = sub.add_parser("review-worktree", help="static review before commit (tracked files only)")
    dirty.add_argument("--repo", type=Path, default=Path("."))
    dirty.add_argument("--scope", choices=("staged", "unstaged", "all"), default="staged")
    dirty.add_argument("--policy", type=Path)
    dirty.add_argument("--max-diff-bytes", type=int, default=250_000)
    dirty.add_argument("--fail-on", choices=("none", "high", "medium"), default="none")
    prepush = sub.add_parser("pre-push-check", help="opt-in Git pre-push stdin gate; no remote call")
    prepush.add_argument("--repo", type=Path, default=Path("."))
    prepush.add_argument("--new-branch-base", help="required explicit full SHA for newly created remote branches")
    prepush.add_argument("--fail-on", choices=("none", "high", "medium"), default="high")
    pr = sub.add_parser("pr-check", help="read-only committed diff check with safe PR summary")
    pr.add_argument("--repo", type=Path, default=Path("."))
    pr.add_argument("--base", required=True)
    pr.add_argument("--head", required=True)
    pr.add_argument("--fail-on", choices=("none", "high", "medium"), default="high")
    pr.add_argument("--summary-file", type=Path, help="trusted existing absolute Actions summary file")
    pr.add_argument("--emit-annotations", action="store_true")
    ai = sub.add_parser("ai-review", help="two-stage BYOK AI code review (Finder -> Verifier -> Grounder)")
    ai.add_argument("--repo", type=Path, default=Path("."))
    ai.add_argument("--scope", choices=("commit", "staged", "unstaged", "worktree"), default="commit")
    ai.add_argument("--base", default="HEAD~1")
    ai.add_argument("--head", default="HEAD")
    ai.add_argument("--provider", choices=("anthropic", "openai-compat", "ollama"), default="anthropic")
    ai.add_argument("--model", required=True, help="model ID for the selected provider")
    ai.add_argument("--base-url", help="optional base URL for openai-compat providers")
    ai.add_argument("--api-key-env", help="env var holding provider API key")
    ai.add_argument("--policy", type=Path, help="optional explicit task policy JSON")
    ai.add_argument("--max-diff-bytes", type=int, default=500_000)
    ai.add_argument("--max-context-chars", type=int, default=24_000)
    ai.add_argument("--max-chunks", type=int, default=8, help="maximum per-file diff chunks to send to the model")
    ai.add_argument("--max-output-chars", type=int, default=12_000)
    ai.add_argument("--timeout", type=int, default=60)
    ai.add_argument("--no-verifier", action="store_true", help="skip falsification/verifier pass")
    ai.add_argument("--plan", action="store_true", help="print metadata-only plan without calling any model")
    ai.add_argument("--confirm-upload", action="store_true", help="approve sending diff/context to external provider")
    ai.add_argument("--confirm-share-with-local-model", action="store_true", help="approve sending diff/context to local Ollama")
    ai.add_argument("--analyzers", default="none",
                    help="opt-in external analyzers: none, auto, or comma-separated list (ruff,mypy,bandit,semgrep,gitleaks,eslint,tsc,go_vet)")
    ai.add_argument("--allow-repo-tools", action="store_true",
                    help="permit repo-config analyzers (mypy, eslint, tsc, go_vet)")
    ai.add_argument("--semgrep-config", type=Path, help="local semgrep rules path (network downloads disabled)")
    ai.add_argument("--analyzer-timeout", type=int, default=30)
    ai.add_argument("--format", choices=("markdown", "json"), default="markdown")
    ai.add_argument("--fail-on", choices=("none", "high", "medium"), default="none")
    an = sub.add_parser("analyze", help="run opt-in installed external static analyzers on changed files (no AI call)")
    an.add_argument("--repo", type=Path, default=Path("."))
    an.add_argument("--scope", choices=("commit", "staged", "unstaged", "worktree"), default="worktree")
    an.add_argument("--base", default="HEAD~1")
    an.add_argument("--head", default="HEAD")
    an.add_argument("--analyzers", default="auto",
                    help="auto or comma-separated list (ruff,mypy,bandit,semgrep,gitleaks,eslint,tsc,go_vet)")
    an.add_argument("--allow-repo-tools", action="store_true",
                    help="permit repo-config analyzers (mypy, eslint, tsc, go_vet)")
    an.add_argument("--semgrep-config", type=Path, help="local semgrep rules path (network downloads disabled)")
    an.add_argument("--analyzer-timeout", type=int, default=30)
    an.add_argument("--max-diff-bytes", type=int, default=80_000)
    an.add_argument("--format", choices=("markdown", "json"), default="markdown")
    an.add_argument("--fail-on", choices=("none", "high", "medium"), default="none")
    pub = sub.add_parser("pr-publish", help="publish sticky PR summary + deduplicated inline comments (dry-run by default)")
    pub.add_argument("--review", type=Path, required=True, help="JSON output from ai-review, analyze, or review")
    pub.add_argument("--repo", required=True, help="GitHub repository in owner/name format")
    pub.add_argument("--pr", type=int, required=True, help="pull request number")
    pub.add_argument("--min-severity", choices=("high", "medium", "low"), default="medium")
    pub.add_argument("--max-inline", type=int, default=15)
    pub.add_argument("--token-env", default="GITHUB_TOKEN")
    pub.add_argument("--api-base", default="https://api.github.com")
    pub.add_argument("--timeout", type=int, default=30)
    pub.add_argument("--publish", action="store_true", help="actually post/update comments on GitHub (otherwise dry-run)")
    b_init = sub.add_parser("benchmark-init", help="generate NOT_RUN benchmark result templates (offline)")
    b_init.add_argument("--cases", type=Path, default=Path("benchmarks/cases.json"))
    b_init.add_argument("--controls", type=Path, default=Path("benchmarks/controls.json"))
    b_init.add_argument("--include-controls", action="store_true")
    b_init.add_argument("--reviewer", required=True)
    b_init.add_argument("--configuration", default="default")
    b_init.add_argument("--version", default="")
    b_ctrl = sub.add_parser("benchmark-controls", help="run offline static checks on synthetic clean-change controls")
    b_ctrl.add_argument("--controls", type=Path, default=Path("benchmarks/controls.json"))
    b_ctrl.add_argument("--reviewer", default="ai-code-reviewer-static")
    b_ctrl.add_argument("--analyzers", default="none")
    b_ctrl.add_argument("--allow-repo-tools", action="store_true")
    b_ctrl.add_argument("--format", choices=("json", "markdown"), default="json")
    b_ctrl.add_argument("--fail-on-false-alarm", action="store_true")
    b_score = sub.add_parser("benchmark-score", help="validate result records and compute offline benchmark scorecard")
    b_score.add_argument("--results", type=Path, nargs="+", required=True)
    b_score.add_argument("--cases", type=Path, help="optional cases.json to enforce pinned base/head SHAs")
    b_score.add_argument("--references", type=Path, help="optional reference/adjudicated findings JSON")
    b_score.add_argument("--line-tolerance", type=int, default=5)
    b_score.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)
    try:
        if args.command == "benchmark-init":
            cases_doc = load_json_bounded(args.cases)
            controls_doc = load_json_bounded(args.controls) if args.include_controls else None
            skeletons = init_result_skeletons(
                cases_doc,
                reviewer=args.reviewer,
                configuration=args.configuration,
                version=args.version,
                controls_doc=controls_doc,
            )
            print(json.dumps(skeletons, indent=2, ensure_ascii=True))
            return 0
        if args.command == "benchmark-controls":
            controls_doc = load_json_bounded(args.controls)
            records = run_static_controls(
                controls_doc,
                reviewer=args.reviewer,
                analyzers=args.analyzers,
                allow_repo_tools=args.allow_repo_tools,
            )
            if args.format == "json":
                print(json.dumps(records, indent=2, ensure_ascii=True))
            else:
                scorecard = evaluate_benchmark(records)
                print(format_scorecard_markdown(scorecard))
            has_false_alarms = any(bool(rec["findings"]) for rec in records)
            return 3 if args.fail_on_false_alarm and has_false_alarms else 0
        if args.command == "benchmark-score":
            cases_by_id: dict[str, dict[str, Any]] | None = None
            if args.cases is not None:
                cases_doc = load_json_bounded(args.cases)
                raw_cases = cases_doc.get("cases") if isinstance(cases_doc, dict) else None
                if not isinstance(raw_cases, list):
                    raise BenchmarkError("INVALID_CASES_DOC")
                cases_by_id = {c["id"]: c for c in raw_cases if isinstance(c, dict) and isinstance(c.get("id"), str)}
            records = load_result_records(args.results, cases_by_id=cases_by_id)
            refs = load_json_bounded(args.references) if args.references is not None else None
            scorecard = evaluate_benchmark(records, refs, line_tolerance=args.line_tolerance)
            print(
                json.dumps(scorecard, indent=2, ensure_ascii=True)
                if args.format == "json"
                else format_scorecard_markdown(scorecard)
            )
            return 0
        if args.command == "pr-publish":
            report_in = _read_review_file(args.review, max_bytes=256_000)
            client = (
                GitHubPRClient.from_env(args.token_env, api_base=args.api_base, timeout=args.timeout)
                if args.publish
                else None
            )
            result = publish_pr_review(
                report_in,
                args.repo,
                args.pr,
                client=client,
                min_severity=args.min_severity,
                max_inline=args.max_inline,
                dry_run=not args.publish,
            )
            print(json.dumps(result, indent=2, ensure_ascii=True))
            return 0
        if args.command == "analyze":
            selected = parse_analyzer_selection(args.analyzers)
            root, base_sha, head_sha, diff_sha256, paths, added_positions = read_diff_identity(
                args.repo,
                scope=args.scope,
                base=args.base if args.scope == "commit" else None,
                head=args.head if args.scope == "commit" else None,
                max_diff_bytes=args.max_diff_bytes,
            )
            results, findings = run_analyzers(
                root,
                paths,
                added_positions,
                selected,
                allow_repo_tools=args.allow_repo_tools,
                semgrep_config=args.semgrep_config,
                timeout=args.analyzer_timeout,
            )
            report = {
                "schema_version": "analyzer-report-v1",
                "scope": args.scope,
                "base_sha": base_sha,
                "head_sha": head_sha,
                "diff_sha256": diff_sha256,
                "changed_paths": list(paths),
                "analyzer_results": list(results),
                "findings": list(findings),
                "model_calls": 0,
                "semantic_correctness_verified": False,
                "merge_authorized": False,
            }
            print(
                json.dumps(report, indent=2, ensure_ascii=True)
                if args.format == "json"
                else format_analyzer_markdown(report)
            )
            levels = {"none": set(), "high": {"high"}, "medium": {"high", "medium"}}
            return 3 if any(f["severity"] in levels[args.fail_on] for f in findings) else 0
        if args.command == "pre-push-check":
            incoming = sys.stdin.read(MAX_INPUT_CHARS + 1)
            result = check_push(args.repo, incoming, new_branch_base=args.new_branch_base,
                                fail_on=args.fail_on)
            print(json.dumps(result, indent=2, ensure_ascii=True))
            return 3 if result["status"] == "BLOCKED" else 0
        if args.command == "pr-check":
            report = review(args.repo, args.base, args.head, max_bytes=200_000)
            summary = summarize(report)
            if args.summary_file is not None:
                append_summary(args.summary_file, summary)
            print(summary)
            if args.emit_annotations:
                for item in annotations(report):
                    print(item)
            levels = {"none": set(), "high": {"high"}, "medium": {"high", "medium"}}
            return 3 if any(x["severity"] in levels[args.fail_on] for x in report["findings"]) else 0
        if args.command == "ci-triage":
            print(json.dumps(diagnose_ci_file(args.input), indent=2))
            return 0
        if args.command == "fix-plan":
            print(json.dumps(plan_repairs(_read_review_file(args.review),
                                          attempt=args.attempt, max_attempts=args.max_attempts), indent=2))
            return 0
        if args.command == "fix-recheck":
            evidence = None
            if args.behavior_evidence is not None:
                record = _read_review_file(args.behavior_evidence)
                if set(record) != {"checks"} or not isinstance(record["checks"], list):
                    raise FixCycleError("INVALID_BEHAVIOR_EVIDENCE")
                evidence = record["checks"]
            print(json.dumps(recheck_fixes(args.repo, _read_review_file(args.review), args.new_head,
                                          behavior_evidence=evidence), indent=2))
            return 0
        policy = load_policy(args.policy) if args.policy else None
        if args.command == "ai-review":
            selected = parse_analyzer_selection(args.analyzers)
            chunks, total_chunks = build_review_chunks(
                args.repo,
                scope=args.scope,
                base=args.base if args.scope == "commit" else None,
                head=args.head if args.scope == "commit" else None,
                policy=policy,
                max_diff_bytes=args.max_diff_bytes,
                max_context_chars=args.max_context_chars,
                max_chunks=args.max_chunks,
                analyzers=selected,
                allow_repo_tools=args.allow_repo_tools,
                semgrep_config=args.semgrep_config,
                analyzer_timeout=args.analyzer_timeout,
            )
            if args.plan:
                meta = chunks[0].metadata()
                meta["chunks_planned"] = len(chunks)
                meta["chunks_total"] = total_chunks
                meta["chunks_skipped_budget"] = max(0, total_chunks - len(chunks))
                print(json.dumps(meta, indent=2, ensure_ascii=True))
                return 0
            if args.provider == "ollama" and not args.confirm_share_with_local_model:
                raise ExperimentBlocked("local_code_share_not_authorized")
            client = build_provider(
                args.provider,
                args.model,
                base_url=args.base_url,
                api_key_env=args.api_key_env,
                timeout=args.timeout,
            )
            if client.destination == "local" and args.provider == "openai-compat" and not (
                args.confirm_share_with_local_model or args.confirm_upload
            ):
                raise ExperimentBlocked("local_code_share_not_authorized")
            result = run_chunked_ai_review(
                chunks,
                client,
                total_chunks=total_chunks,
                verify_findings=not args.no_verifier,
                confirm_upload=args.confirm_upload,
                max_output_chars=args.max_output_chars,
            )
            print(
                json.dumps(result, indent=2, ensure_ascii=True)
                if args.format == "json"
                else format_ai_review_markdown(result)
            )
            if result["status"] != "COMPLETED":
                return 4
            levels = {"none": set(), "high": {"high"}, "medium": {"high", "medium"}}
            return 3 if any(f["severity"] in levels[args.fail_on] for f in result["findings"]) else 0
        if args.command == "validate-agent-findings":
            report = validate_agent_findings(
                args.repo, args.base, args.head,
                _read_review_file(args.agent_report), policy,
                max_input_chars=args.max_input_chars,
            )
            print(json.dumps(report, indent=2, ensure_ascii=True))
            return 4 if report["rejected_count"] else 0
        if args.command == "review-worktree":
            report = review_worktree(args.repo, args.scope, policy, args.max_diff_bytes)
            print(json.dumps(report, indent=2, ensure_ascii=True))
            fail = {"none": set(), "high": {"high"}, "medium": {"high", "medium"}}[args.fail_on]
            return 3 if any(f["severity"] in fail for f in report["findings"]) else 0
        if args.command in ("plan-ai", "ai-review-local"):
            if args.command == "ai-review-local" and not args.confirm_share_with_local_model:
                raise ExperimentBlocked("local_code_share_not_authorized")
            packet = prepare_packet(args.repo, args.base, args.head, policy,
                                    max_chars=args.max_input_chars)
            if args.command == "plan-ai":
                print(json.dumps(packet.metadata(args.mode), indent=2, ensure_ascii=True))
                return 0
            backend = LocalOllamaBackend(args.model, timeout=args.timeout)
            result = run_experiment(packet, backend, mode=args.mode,
                                    max_output_chars=args.max_output_chars)
            print(json.dumps(result, indent=2, ensure_ascii=True))
            return 0 if result["status"] == "COMPLETED" else 4
        report = review(args.repo, args.base, args.head, policy, args.max_diff_bytes)
    except (FixCycleError, ValueError, OSError) as exc:
        # No filenames, logs or raw source in user-facing parse error.
        code = str(exc) if isinstance(exc, (FixCycleError, ValueError)) else "FILE_READ_FAILED"
        print(f"review blocked: {code}", file=sys.stderr)
        return 2
    except (GitReviewError, PolicyError, ExperimentBlocked, OllamaError, ProviderError, AnalyzerError, GitHubPublishError, BenchmarkError) as exc:
        print(f"review error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=True)
          if args.format == "json" else markdown(report))
    levels = {"none": set(), "high": {"high"}, "medium": {"high", "medium"}}
    return 3 if any(f["severity"] in levels[args.fail_on] for f in report["findings"]) else 0
