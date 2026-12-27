"""Safe GitHub Actions summary and optional annotation formatting for static reports.

No GitHub API, PR comments, network calls, or project source modifications.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

MAX_FINDINGS = 100
MAX_SUMMARY_CHARS = 48_000


def _safe_markdown(value: Any) -> str:
    """Escape untrusted table-cell text, including links/images and controls.

    Paths and summaries can originate from an untrusted pull request. Do not
    let them embed Markdown images, links, or terminal control sequences.
    """
    if not isinstance(value, str):
        return ""
    cleaned = "".join(
        "\ufffd" if 0xD800 <= ord(ch) <= 0xDFFF
        else " " if ord(ch) < 32 or 127 <= ord(ch) <= 159 or ch in ("\u2028", "\u2029")
        else ch
        for ch in value
    )
    # Escape backslashes first so later Markdown escapes remain effective.
    for marker in ("\\", "|", "`", "[", "]", "(", ")", "!", "*", "_"):
        cleaned = cleaned.replace(marker, "\\" + marker)
    return cleaned.replace("<", "&lt;").replace(">", "&gt;")[:400]


def _workflow_sanitize(value: str) -> str:
    """Remove controls that GitHub's %0A/%0D escaping does not cover.

    Untrusted Git paths and finding text must not emit terminal escapes, NUL,
    C1 controls, Unicode line separators, or lone surrogates in GitHub workflow
    commands. Keep CR/LF for the protocol-specific percent encoding below.
    """
    return "".join(
        "\ufffd" if 0xD800 <= ord(char) <= 0xDFFF
        else " " if ((ord(char) < 32 and char not in ("\r", "\n"))
                     or 127 <= ord(char) <= 159 or char in ("\u2028", "\u2029"))
        else char for char in value
    )


def _github_prop(value: str) -> str:
    cleaned = _workflow_sanitize(value)
    return (cleaned.replace("%", "%25").replace("\r", "%0D")
            .replace("\n", "%0A").replace(":", "%3A")
            .replace(",", "%2C"))


def _github_data(value: str) -> str:
    cleaned = _workflow_sanitize(value)
    return cleaned.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def summarize(report: dict[str, Any]) -> str:
    """Render limited, human-readable static findings with explicit uncertainty."""
    findings = report.get("findings")
    if not isinstance(findings, list):
        raise ValueError("INVALID_FINDINGS")
    counts = Counter(f.get("severity", "unknown") for f in findings if isinstance(f, dict))
    text = [
        "## AI Code Reviewer — local static checks", "",
        f"**Results:** {len(findings)} heuristic findings "
        f"(high: {counts['high']}, medium: {counts['medium']}, low: {counts['low']}).", "",
        f"**Commit range:** `{_safe_markdown(report.get('base_sha'))[:12]}` → "
        f"`{_safe_markdown(report.get('head_sha'))[:12]}`", "",
        "These findings are **unverified warnings**. No model, tests, or PR review "
        "approval has been performed; zero findings is not a clean-code guarantee.", "",
    ]
    if findings:
        text.extend(["| Severity | Rule | Location | Finding |", "| --- | --- | --- | --- |"])
        for item in findings[:MAX_FINDINGS]:
            if not isinstance(item, dict):
                continue
            path = _safe_markdown(item.get("path"))
            line = item.get("line")
            location = f"{path}:{line}" if isinstance(line, int) and line > 0 else path or "task policy"
            text.append(f"| {_safe_markdown(item.get('severity'))} | "
                        f"{_safe_markdown(item.get('rule_id'))} | {location} | "
                        f"{_safe_markdown(item.get('summary'))} |")
        if len(findings) > MAX_FINDINGS:
            text.extend(["", f"Additional {len(findings) - MAX_FINDINGS} findings omitted from summary."])
    else:
        text.append("No configured static rules triggered; semantic review and tests remain required.")
    text.extend(["", "Review status: **UNVERIFIED**, no automatic fix or merge authorization.", ""])
    result = "\n".join(text)
    if len(result) > MAX_SUMMARY_CHARS:
        raise ValueError("SUMMARY_TOO_LARGE")
    return result


def annotations(report: dict[str, Any]) -> list[str]:
    """Safe GitHub workflow warnings; do not interpolate raw source excerpts."""
    findings = report.get("findings")
    if not isinstance(findings, list):
        raise ValueError("INVALID_FINDINGS")
    output = []
    for finding in findings[:MAX_FINDINGS]:
        if not isinstance(finding, dict):
            continue
        path, line = finding.get("path"), finding.get("line")
        if not isinstance(path, str) or not path or type(line) is not int or not 1 <= line <= 2147483647:
            continue
        if len(path) > 1024:
            continue
        rule = str(finding.get("rule_id", "STATIC"))[:32]
        title = _github_prop("AI Code Reviewer " + rule)
        message = _github_data(("Unverified static warning: " + str(finding.get("summary", "")))[:450])
        output.append(f"::warning file={_github_prop(path)},line={line},title={title}::{message}")
    return output


def append_summary(path: Path, content: str) -> None:
    """Write only to explicitly supplied GitHub Step Summary path."""
    if not path.is_absolute() or not path.is_file():
        raise ValueError("SUMMARY_PATH_MUST_BE_EXISTING_ABSOLUTE_FILE")
    if len(content) > MAX_SUMMARY_CHARS:
        raise ValueError("SUMMARY_TOO_LARGE")
    # Path is supplied by the trusted runner, not from a PR or repository file.
    with path.open("a", encoding="utf-8") as handle:
        handle.write(content)
