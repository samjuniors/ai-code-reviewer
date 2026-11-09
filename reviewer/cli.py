"""Read-only CLI for committed Git diffs and explicit task-scope policies."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from typing import Any
from .engine import review
from .experiment import ExperimentBlocked, prepare_packet
from .gitdiff import GitReviewError, MAX_DIFF_BYTES
from .policy import PolicyError, load_policy

def markdown(report: dict[str, Any]) -> str:
    lines = ["# Local review (static checks only)", "",
             f"Commits: {report['base_sha'][:12]} -> {report['head_sha'][:12]}",
             f"Changed paths: {len(report['changed_paths'])}; findings: {len(report['findings'])}", ""]
    if not report["findings"]:
        lines.append("No configured static rules triggered. **This is not a clean-code guarantee.**")
    for finding in report["findings"]:
        where = finding["path"] or "task policy"
        if finding["line"] is not None:
            where += f":{finding['line']}"
        lines.extend([f"## {finding['severity'].upper()} — {finding['rule_id']}",
                      f"- {finding['summary']}",
                      f"- Location: {where}",
                      f"- Evidence: {finding['evidence']}",
                      f"- Status: {finding['verification_status']}", ""])
    if report["acceptance_criteria"]:
        lines.append("## Declared acceptance criteria — NOT VERIFIED")
        for item in report["acceptance_criteria"]:
            lines.append(f"- {item.replace(chr(10), ' ').replace(chr(13), ' ')}")
        lines.append("")
    lines.extend(["## Limitations", *[f"- {c}" for c in report["caveats"]]])
    return "\n".join(lines)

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
    args = parser.parse_args(argv)
    try:
        policy = load_policy(args.policy) if args.policy else None
        if args.command == "plan-ai":
            packet = prepare_packet(args.repo, args.base, args.head, policy,
                                    max_chars=args.max_input_chars)
            print(json.dumps(packet.metadata(args.mode), indent=2, ensure_ascii=False))
            return 0
        report = review(args.repo, args.base, args.head, policy, args.max_diff_bytes)
    except (GitReviewError, PolicyError, ExperimentBlocked) as exc:
        print(f"review error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False)
          if args.format == "json" else markdown(report))
    levels = {"none": set(), "high": {"high"}, "medium": {"high", "medium"}}
    return 3 if any(f["severity"] in levels[args.fail_on] for f in report["findings"]) else 0
