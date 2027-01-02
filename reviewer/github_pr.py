"""Safe, deduplicated GitHub PR summary and inline comment publisher.

Design & security boundaries:
- Zero external dependencies (stdlib urllib/json/hashlib only).
- Dry-run is the default: publishing requires explicit ``dry_run=False`` (CLI ``--publish``).
- Maintains a single sticky PR summary comment (matched via hidden HTML marker
  ``<!-- ai-code-reviewer:summary:v1 -->``) updated in-place on subsequent pushes.
- Posts inline review comments only for grounded ``high``/``medium`` findings on valid
  added diff lines, deduplicated across runs via deterministic fingerprint markers
  (``<!-- ai-code-reviewer:fp:<hex16> -->``).
- Only ever submits ``event: "COMMENT"`` reviews; never approves or requests changes.
- Redirects denied, HTTPS enforced for non-loopback hosts, response bodies bounded and
  closed, tokens never echoed in errors or returned records, and detected secret text
  always withheld.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from . import __version__
from typing import Any, Protocol

from .experiment import _sensitive
from .pr_checks import MAX_SUMMARY_CHARS, _safe_markdown

SUMMARY_MARKER = "<!-- ai-code-reviewer:summary:v1 -->"
_FP_RE = re.compile(r"<!--\s*ai-code-reviewer:fp:([0-9a-f]{16})\s*-->")
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_ENV_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_CODE_TOKEN_RE = re.compile(r"[^A-Za-z0-9_.:/-]")

DEFAULT_API_BASE = "https://api.github.com"
MAX_INLINE_COMMENTS_DEFAULT = 15
MAX_INLINE_COMMENTS_CAP = 30
MAX_RESPONSE_BYTES = 256_000
MAX_PAGES = 5
MAX_INLINE_BODY_CHARS = 2_000
DEFAULT_TIMEOUT_SECONDS = 30

_SEV_RANK = {"high": 0, "medium": 1, "low": 2}
_SECRET_RULES = frozenset({"SEC001", "gitleaks"})


class GitHubPublishError(RuntimeError):
    """Sanitized GitHub PR publishing error (never echoes tokens or response bodies)."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise GitHubPublishError("GITHUB_REDIRECT_DENIED")


class PRTransport(Protocol):
    def list_issue_comments(self, repo: str, pr_number: int) -> list[dict[str, Any]]: ...
    def create_issue_comment(self, repo: str, pr_number: int, body: str) -> dict[str, Any]: ...
    def update_issue_comment(self, repo: str, comment_id: int, body: str) -> dict[str, Any]: ...
    def list_review_comments(self, repo: str, pr_number: int) -> list[dict[str, Any]]: ...
    def create_review(
        self, repo: str, pr_number: int, commit_id: str, comments: list[dict[str, Any]]
    ) -> dict[str, Any]: ...


def _is_loopback_host(host: str | None) -> bool:
    if not host:
        return False
    lowered = host.lower()
    if lowered == "localhost":
        return True
    try:
        return ipaddress.ip_address(lowered).is_loopback
    except ValueError:
        return False


def _validate_api_base(api_base: str) -> str:
    parsed = urllib.parse.urlsplit(api_base.rstrip("/"))
    if parsed.scheme not in ("https", "http") or not parsed.hostname:
        raise GitHubPublishError("INVALID_API_BASE")
    if parsed.query or parsed.fragment or parsed.username or parsed.password:
        raise GitHubPublishError("INVALID_API_BASE")
    if parsed.scheme == "http" and not _is_loopback_host(parsed.hostname):
        raise GitHubPublishError("INSECURE_API_BASE_REQUIRES_HTTPS")
    return api_base.rstrip("/")


def _validate_target(repo: str, pr_number: int, head_sha: str) -> None:
    if not isinstance(repo, str) or not _REPO_RE.match(repo) or ".." in repo:
        raise GitHubPublishError("INVALID_REPOSITORY")
    if type(pr_number) is not int or not 1 <= pr_number <= 2147483647:
        raise GitHubPublishError("INVALID_PR_NUMBER")
    if not isinstance(head_sha, str) or not _SHA_RE.match(head_sha):
        raise GitHubPublishError("INVALID_HEAD_SHA")


def _safe_rel_path(path: Any) -> str | None:
    if not isinstance(path, str) or not path or len(path) > 512:
        return None
    if "\x00" in path or "\\" in path or path.startswith("/"):
        return None
    parts = path.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return None
    return path


def _scrub(value: Any, limit: int = 350, *, rule_id: str = "", source: str = "") -> str:
    if source == "gitleaks" or rule_id in _SECRET_RULES:
        return "Possible secret material detected; details withheld."
    if not isinstance(value, str):
        return ""
    if _sensitive(value):
        return "Possible sensitive content detected; details withheld."
    return _safe_markdown(value)[:limit]


def compute_fingerprint(item: dict[str, Any]) -> str:
    """Compute a stable 16-hex fingerprint for deduplicating inline PR comments."""
    source = str(item.get("source") or "ai")
    rule = str(item.get("rule_id") or item.get("category") or "finding")
    path = str(item.get("path") or "")
    line = str(item.get("line") or 0)
    summary = " ".join(str(item.get("summary") or "").lower().split())[:200]
    raw = f"{source}|{rule}|{path}|{line}|{summary}".encode("utf-8", "replace")
    return hashlib.sha256(raw).hexdigest()[:16]


def _normalize_inline_candidates(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Collect normalized findings from ai-review, analyze, or static review reports."""
    schema = str(report.get("schema_version") or "")
    candidates: list[dict[str, Any]] = []

    def _add(entry: dict[str, Any], source: str) -> None:
        if not isinstance(entry, dict):
            return
        if entry.get("in_diff") is False:
            return
        sev = str(entry.get("severity") or "").lower()
        if sev not in ("high", "medium", "low"):
            return
        path = _safe_rel_path(entry.get("path"))
        line = entry.get("line")
        if path is None or type(line) is not int or not 1 <= line <= 2147483647:
            return
        rule_id = str(entry.get("rule_id") or entry.get("category") or source)
        candidates.append({
            "source": source,
            "analyzer": str(entry.get("analyzer") or ""),
            "rule_id": rule_id,
            "severity": sev,
            "path": path,
            "line": line,
            "summary": str(entry.get("summary") or ""),
            "rationale": str(entry.get("rationale") or ""),
            "verifier_confidence": str(entry.get("verifier_confidence") or ""),
            "verifier_reason": str(entry.get("verifier_reason") or ""),
            "verification_status": str(entry.get("verification_status") or "unverified"),
        })

    if schema == "analyzer-report-v1":
        for entry in report.get("findings") or []:
            _add(entry, str(entry.get("analyzer") or "analyzer"))
    elif schema == "ai-review-v1":
        for entry in report.get("findings") or []:
            _add(entry, "ai")
        for entry in report.get("analyzer_findings") or []:
            _add(entry, str(entry.get("analyzer") or "analyzer"))
        for entry in report.get("static_findings") or []:
            _add(entry, "static")
    else:
        for entry in report.get("findings") or []:
            _add(entry, "static")

    # Deduplicate within the same report by fingerprint; sort highest severity first.
    deduped: list[dict[str, Any]] = []
    seen: set[str] = set()
    candidates.sort(key=lambda x: (_SEV_RANK.get(x["severity"], 3), x["path"], x["line"], x["rule_id"]))
    for item in candidates:
        fp = compute_fingerprint(item)
        if fp in seen:
            continue
        seen.add(fp)
        item["fingerprint"] = fp
        deduped.append(item)
    return deduped


def extract_existing_fingerprints(review_comments: list[dict[str, Any]]) -> set[str]:
    found: set[str] = set()
    for comment in review_comments:
        if not isinstance(comment, dict):
            continue
        body = comment.get("body")
        if isinstance(body, str):
            found.update(_FP_RE.findall(body))
    return found


def find_sticky_summary_comment_id(issue_comments: list[dict[str, Any]]) -> int | None:
    for comment in issue_comments:
        if not isinstance(comment, dict):
            continue
        body = comment.get("body")
        cid = comment.get("id")
        if isinstance(body, str) and SUMMARY_MARKER in body and type(cid) is int and cid > 0:
            return cid
    return None


def render_sticky_summary(report: dict[str, Any], *, inline_posted: int = 0, skipped_dups: int = 0) -> str:
    """Render bounded, sanitized sticky PR summary Markdown with explicit uncertainty."""
    schema = str(report.get("schema_version") or "static-review")
    status = _safe_markdown(report.get("status") or "COMPLETED")
    verifier = _safe_markdown(report.get("verifier_status") or "NOT_APPLICABLE")
    base_sha = _safe_markdown(str(report.get("base_sha") or ""))[:12]
    head_sha = _safe_markdown(str(report.get("head_sha") or ""))[:12]

    lines = [
        SUMMARY_MARKER,
        "## AI Code Reviewer",
        "",
        f"**Status:** `{status}`"
        + (f" · **Verifier:** `{verifier}`" if schema == "ai-review-v1" else "")
        + f" · **Commit range:** `{base_sha}` → `{head_sha}`",
    ]
    if schema == "ai-review-v1":
        provider = _safe_markdown(report.get("provider") or "unknown")
        model = _safe_markdown(report.get("model") or "unknown")
        calls = report.get("model_calls", 0)
        dropped = report.get("dropped_by_verifier_count", 0)
        rejected = report.get("rejected_ungrounded_count", 0)
        lines.append(
            f"**Model:** `{provider}` / `{model}` ({calls} calls) · "
            f"**Filtered:** {dropped} dropped by verifier, {rejected} rejected ungrounded"
        )
    if inline_posted or skipped_dups:
        lines.append(
            f"**Inline comments:** {inline_posted} new, {skipped_dups} deduplicated (already posted)"
        )
    lines.append("")

    analyzer_results = report.get("analyzer_results") or []
    if isinstance(analyzer_results, list) and analyzer_results:
        lines.extend(["### External analyzers", ""])
        for res in analyzer_results[:16]:
            if not isinstance(res, dict):
                continue
            name = _safe_markdown(res.get("analyzer") or "unknown")
            st = _safe_markdown(res.get("status") or "UNKNOWN")
            fc = res.get("findings_count", 0)
            ic = res.get("in_diff_count", 0)
            lines.append(f"- `{name}`: **{st}** ({fc} findings, {ic} in diff)")
        lines.append("")

    candidates = _normalize_inline_candidates(report)
    if candidates:
        lines.extend([
            "### Findings (grounded, untested)",
            "",
            "| Severity | Source | Location | Summary |",
            "| --- | --- | --- | --- |",
        ])
        for item in candidates[:50]:
            loc = f"{_safe_markdown(item['path'])}:{item['line']}"
            src = _safe_markdown(
                f"{item['source']}:{item['rule_id']}" if item["source"] != "ai" else f"ai/{item['rule_id']}"
            )
            summary = _scrub(item["summary"], limit=220, rule_id=item["rule_id"], source=item["source"])
            lines.append(f"| {_safe_markdown(item['severity']).upper()} | {src} | `{loc}` | {summary} |")
        if len(candidates) > 50:
            lines.extend(["", f"_…and {len(candidates) - 50} additional findings omitted._"])
    else:
        lines.append("No grounded findings were reported for added lines. **This is not proof of defect-free code.**")

    lines.extend([
        "",
        "---",
        "_Automated findings are grounded hypotheses, not verified defects or merge approval. "
        "No repository tests were executed and no approval/request-changes event was submitted._",
    ])
    body = "\n".join(lines)
    if len(body) > MAX_SUMMARY_CHARS:
        body = body[: MAX_SUMMARY_CHARS - 80] + "\n\n_Summary truncated due to size limit._"
    return body


def render_inline_comment_body(item: dict[str, Any]) -> str:
    fp = item["fingerprint"]
    rule_id = item["rule_id"]
    source = item["source"]
    header_src = source if source == "ai" else f"{source}:{rule_id}"
    summary = _scrub(item["summary"], limit=280, rule_id=rule_id, source=source)
    lines = [
        f"<!-- ai-code-reviewer:fp:{fp} -->",
        f"**[{_safe_markdown(item['severity']).upper()}]** `{_safe_markdown(header_src)}` — {summary}",
    ]
    rationale = _scrub(item.get("rationale", ""), limit=500, rule_id=rule_id, source=source)
    if rationale and source == "ai":
        lines.extend(["", rationale])
    v_reason = _scrub(item.get("verifier_reason", ""), limit=280, rule_id=rule_id, source=source)
    if v_reason:
        conf = _safe_markdown(item.get("verifier_confidence") or "medium")
        lines.extend(["", f"_Verifier ({conf}):_ {v_reason}"])
    status_token = _CODE_TOKEN_RE.sub("", str(item.get("verification_status", "unverified")))[:48] or "unverified"
    lines.extend([
        "",
        f"_Status: `{status_token}` (hypothesis; not merge approval)._",
    ])
    body = "\n".join(lines)
    return body[:MAX_INLINE_BODY_CHARS]


class GitHubPRClient:
    """Minimal, redirect-denying stdlib GitHub REST client for PR comments/reviews."""

    def __init__(
        self,
        token: str,
        *,
        api_base: str = DEFAULT_API_BASE,
        timeout: int = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        if not token or not isinstance(token, str) or "\n" in token or "\r" in token:
            raise GitHubPublishError("GITHUB_TOKEN_MISSING_OR_INVALID")
        if type(timeout) is not int or not 1 <= timeout <= 120:
            raise GitHubPublishError("INVALID_TIMEOUT")
        self._token = token
        self._api_base = _validate_api_base(api_base)
        self._timeout = timeout
        host = urllib.parse.urlsplit(self._api_base).hostname
        proxy_handler = (
            urllib.request.ProxyHandler({})
            if _is_loopback_host(host)
            else urllib.request.ProxyHandler()
        )
        self._opener = urllib.request.build_opener(proxy_handler, _NoRedirect())

    @classmethod
    def from_env(
        cls,
        token_env: str = "GITHUB_TOKEN",
        *,
        api_base: str = DEFAULT_API_BASE,
        timeout: int = DEFAULT_TIMEOUT_SECONDS,
    ) -> "GitHubPRClient":
        if not _ENV_RE.match(token_env):
            raise GitHubPublishError("INVALID_TOKEN_ENV_NAME")
        token = os.environ.get(token_env, "")
        if not token:
            raise GitHubPublishError(f"MISSING_ENV:{token_env}")
        return cls(token, api_base=api_base, timeout=timeout)

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
        url = f"{self._api_base}{path}"
        data = json.dumps(payload, ensure_ascii=True).encode("utf-8") if payload is not None else None
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self._token}",
            "User-Agent": f"ai-code-reviewer/{__version__}",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with self._opener.open(req, timeout=self._timeout) as resp:
                raw = resp.read(MAX_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as exc:
            code = exc.code
            try:
                _ = exc.read(1024)
            finally:
                exc.close()
            if isinstance(code, int) and 300 <= code < 400:
                raise GitHubPublishError("GITHUB_REDIRECT_DENIED") from None
            raise GitHubPublishError(f"GITHUB_HTTP_{code}") from None
        except GitHubPublishError:
            raise
        except (OSError, urllib.error.URLError):
            raise GitHubPublishError("GITHUB_TRANSPORT_ERROR") from None
        if len(raw) > MAX_RESPONSE_BYTES:
            raise GitHubPublishError("GITHUB_RESPONSE_TOO_LARGE")
        try:
            return json.loads(raw.decode("utf-8", "replace"))
        except (ValueError, RecursionError):
            raise GitHubPublishError("GITHUB_INVALID_JSON") from None

    def _paginate(self, base_path: str) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for page in range(1, MAX_PAGES + 1):
            sep = "&" if "?" in base_path else "?"
            data = self._request("GET", f"{base_path}{sep}per_page=100&page={page}")
            if not isinstance(data, list):
                raise GitHubPublishError("GITHUB_UNEXPECTED_LIST_RESPONSE")
            items.extend(x for x in data if isinstance(x, dict))
            if len(data) < 100:
                break
        return items

    def list_issue_comments(self, repo: str, pr_number: int) -> list[dict[str, Any]]:
        return self._paginate(f"/repos/{repo}/issues/{pr_number}/comments")

    def create_issue_comment(self, repo: str, pr_number: int, body: str) -> dict[str, Any]:
        return self._request("POST", f"/repos/{repo}/issues/{pr_number}/comments", {"body": body})

    def update_issue_comment(self, repo: str, comment_id: int, body: str) -> dict[str, Any]:
        return self._request("PATCH", f"/repos/{repo}/issues/comments/{comment_id}", {"body": body})

    def list_review_comments(self, repo: str, pr_number: int) -> list[dict[str, Any]]:
        return self._paginate(f"/repos/{repo}/pulls/{pr_number}/comments")

    def create_review(
        self, repo: str, pr_number: int, commit_id: str, comments: list[dict[str, Any]]
    ) -> dict[str, Any]:
        # Always submit COMMENT; never APPROVE or REQUEST_CHANGES.
        return self._request(
            "POST",
            f"/repos/{repo}/pulls/{pr_number}/reviews",
            {"commit_id": commit_id, "event": "COMMENT", "comments": comments},
        )


def publish_pr_review(
    report: dict[str, Any],
    repo: str,
    pr_number: int,
    *,
    client: PRTransport | None = None,
    min_severity: str = "medium",
    max_inline: int = MAX_INLINE_COMMENTS_DEFAULT,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Build (and if ``dry_run=False``, publish) sticky PR summary + deduplicated inline comments."""
    if min_severity not in ("high", "medium", "low"):
        raise GitHubPublishError("INVALID_MIN_SEVERITY")
    if type(max_inline) is not int or not 0 <= max_inline <= MAX_INLINE_COMMENTS_CAP:
        raise GitHubPublishError("INVALID_MAX_INLINE")
    head_sha = str(report.get("head_sha") or "")
    _validate_target(repo, pr_number, head_sha)

    allowed_rank = _SEV_RANK[min_severity]
    all_candidates = _normalize_inline_candidates(report)
    eligible = [item for item in all_candidates if _SEV_RANK[item["severity"]] <= allowed_rank]

    if dry_run:
        planned = eligible[:max_inline]
        summary_body = render_sticky_summary(report, inline_posted=len(planned), skipped_dups=0)
        return {
            "schema_version": "pr-publish-v1",
            "status": "DRY_RUN",
            "repo": repo,
            "pr_number": pr_number,
            "head_sha": head_sha,
            "summary_action": "WOULD_CREATE_OR_UPDATE",
            "summary_chars": len(summary_body),
            "summary_body": summary_body,
            "inline_comments_planned": [
                {"path": item["path"], "line": item["line"], "side": "RIGHT", "fingerprint": item["fingerprint"], "body": render_inline_comment_body(item)}
                for item in planned
            ],
            "inline_posted_count": 0,
            "skipped_duplicates_count": 0,
            "api_calls": 0,
            "review_event": "COMMENT",
            "merge_authorized": False,
        }

    if client is None:
        raise GitHubPublishError("GITHUB_CLIENT_REQUIRED")

    api_calls = 0
    existing_review_comments = client.list_review_comments(repo, pr_number)
    api_calls += 1
    existing_fps = extract_existing_fingerprints(existing_review_comments)

    to_post: list[dict[str, Any]] = []
    skipped_dups = 0
    for item in eligible:
        if item["fingerprint"] in existing_fps:
            skipped_dups += 1
            continue
        if len(to_post) >= max_inline:
            break
        to_post.append({
            "path": item["path"],
            "line": item["line"],
            "side": "RIGHT",
            "body": render_inline_comment_body(item),
        })

    if to_post:
        client.create_review(repo, pr_number, head_sha, to_post)
        api_calls += 1

    existing_issue_comments = client.list_issue_comments(repo, pr_number)
    api_calls += 1
    sticky_id = find_sticky_summary_comment_id(existing_issue_comments)
    summary_body = render_sticky_summary(report, inline_posted=len(to_post), skipped_dups=skipped_dups)

    if sticky_id is not None:
        client.update_issue_comment(repo, sticky_id, summary_body)
        summary_action = "UPDATED"
    else:
        created = client.create_issue_comment(repo, pr_number, summary_body)
        sticky_id = created.get("id") if isinstance(created, dict) else None
        summary_action = "CREATED"
    api_calls += 1

    return {
        "schema_version": "pr-publish-v1",
        "status": "PUBLISHED",
        "repo": repo,
        "pr_number": pr_number,
        "head_sha": head_sha,
        "summary_action": summary_action,
        "summary_comment_id": sticky_id,
        "summary_chars": len(summary_body),
        "inline_posted_count": len(to_post),
        "skipped_duplicates_count": skipped_dups,
        "api_calls": api_calls,
        "review_event": "COMMENT",
        "merge_authorized": False,
    }
