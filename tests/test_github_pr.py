"""Offline unit tests for sticky GitHub PR summary and deduplicated inline comments."""
from __future__ import annotations

import http.server
import io
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from reviewer import cli
from reviewer.github_pr import (
    SUMMARY_MARKER,
    GitHubPRClient,
    GitHubPublishError,
    compute_fingerprint,
    publish_pr_review,
    render_sticky_summary,
)

BASE_SHA = "1" * 40
HEAD_SHA = "a" * 40


def _sample_ai_report() -> dict:
    return {
        "schema_version": "ai-review-v1",
        "status": "COMPLETED",
        "verifier_status": "COMPLETED",
        "provider": "anthropic",
        "model": "claude-sonnet-4-5",
        "model_calls": 2,
        "base_sha": BASE_SHA,
        "head_sha": HEAD_SHA,
        "dropped_by_verifier_count": 1,
        "rejected_ungrounded_count": 1,
        "analyzer_results": [
            {"analyzer": "ruff", "status": "COMPLETED", "findings_count": 1, "in_diff_count": 1},
            {"analyzer": "gitleaks", "status": "NOT_INSTALLED", "findings_count": 0, "in_diff_count": 0},
        ],
        "analyzer_findings": [
            {
                "analyzer": "ruff",
                "rule_id": "F821",
                "severity": "high",
                "path": "app.py",
                "line": 12,
                "summary": "Undefined name `boom`",
                "in_diff": True,
                "verification_status": "analyzer_evidence",
            },
            {
                "analyzer": "ruff",
                "rule_id": "E501",
                "severity": "medium",
                "path": "app.py",
                "line": 2,
                "summary": "Pre-existing line too long (not in diff)",
                "in_diff": False,
                "verification_status": "analyzer_evidence",
            },
        ],
        "static_findings": [
            {
                "rule_id": "SEC001",
                "severity": "high",
                "path": "cfg.py",
                "line": 4,
                "summary": "Possible secret ghp_" + "X" * 30,
                "verification_status": "static_evidence",
            }
        ],
        "findings": [
            {
                "path": "app.py",
                "line": 15,
                "severity": "high",
                "category": "security",
                "summary": "Injection via [click](https://evil.example) ![img](https://evil.example/x.png)",
                "rationale": "Untrusted arg reaches shell=True",
                "verifier_confidence": "high",
                "verifier_reason": "Verified directly in diff hunk",
                "verification_status": "verifier_kept_untested",
            },
            {
                "path": "app.py",
                "line": 20,
                "severity": "low",
                "category": "maintainability",
                "summary": "Minor nit should be excluded when min_severity=medium",
                "rationale": "Style only",
                "verification_status": "verifier_kept_untested",
            },
            {
                "path": "../escape.py",
                "line": 1,
                "severity": "high",
                "category": "security",
                "summary": "Traversal path must be dropped",
                "rationale": "bad path",
                "verification_status": "verifier_kept_untested",
            },
        ],
    }


class _FakePRTransport:
    def __init__(self, issue_comments=None, review_comments=None) -> None:
        self.issue_comments = list(issue_comments or [])
        self.review_comments = list(review_comments or [])
        self.created_issue_comments: list[str] = []
        self.updated_issue_comments: list[tuple[int, str]] = []
        self.created_reviews: list[tuple[str, list[dict]]] = []

    def list_issue_comments(self, repo: str, pr_number: int) -> list[dict]:
        return list(self.issue_comments)

    def create_issue_comment(self, repo: str, pr_number: int, body: str) -> dict:
        self.created_issue_comments.append(body)
        return {"id": 99}

    def update_issue_comment(self, repo: str, comment_id: int, body: str) -> dict:
        self.updated_issue_comments.append((comment_id, body))
        return {"id": comment_id}

    def list_review_comments(self, repo: str, pr_number: int) -> list[dict]:
        return list(self.review_comments)

    def create_review(self, repo: str, pr_number: int, commit_id: str, comments: list[dict]) -> dict:
        self.created_reviews.append((commit_id, list(comments)))
        return {"id": 500}


class GitHubPRPublisherTests(unittest.TestCase):
    def test_dry_run_makes_zero_api_calls_and_sanitizes_output(self) -> None:
        report = _sample_ai_report()
        res = publish_pr_review(report, "owner/repo", 7, dry_run=True)
        self.assertEqual(res["status"], "DRY_RUN")
        self.assertEqual(res["api_calls"], 0)
        self.assertEqual(res["review_event"], "COMMENT")
        self.assertFalse(res["merge_authorized"])
        # Expected inline: ruff F821 (in diff), SEC001, AI security finding (low nit, non-diff E501, and ../escape.py dropped).
        planned = res["inline_comments_planned"]
        self.assertEqual(len(planned), 3)
        self.assertIn(SUMMARY_MARKER, res["summary_body"])
        self.assertIn("gitleaks", res["summary_body"])
        self.assertIn("NOT\\_INSTALLED", res["summary_body"])
        # Secret pattern and raw markdown links/images must not appear unescaped.
        dump = json.dumps(res)
        self.assertNotIn("ghp_" + "X" * 30, dump)
        self.assertNotIn("![img](https://evil.example", res["summary_body"])
        self.assertNotIn("[click](https://evil.example)", res["summary_body"])

    def test_publish_creates_sticky_then_updates_and_deduplicates_inline(self) -> None:
        report = _sample_ai_report()
        first = _FakePRTransport()
        r1 = publish_pr_review(report, "owner/repo", 42, client=first, dry_run=False)
        self.assertEqual(r1["status"], "PUBLISHED")
        self.assertEqual(r1["summary_action"], "CREATED")
        self.assertEqual(r1["inline_posted_count"], 3)
        self.assertEqual(r1["skipped_duplicates_count"], 0)
        self.assertEqual(len(first.created_issue_comments), 1)
        self.assertEqual(len(first.created_reviews), 1)
        self.assertEqual(first.created_reviews[0][0], HEAD_SHA)

        # Simulate push/re-run where sticky summary + all inline review comments already exist.
        second = _FakePRTransport(
            issue_comments=[{"id": 99, "body": first.created_issue_comments[0]}],
            review_comments=list(first.created_reviews[0][1]),
        )
        r2 = publish_pr_review(report, "owner/repo", 42, client=second, dry_run=False)
        self.assertEqual(r2["summary_action"], "UPDATED")
        self.assertEqual(r2["summary_comment_id"], 99)
        self.assertEqual(r2["inline_posted_count"], 0)
        self.assertEqual(r2["skipped_duplicates_count"], 3)
        self.assertEqual(second.created_issue_comments, [])
        self.assertEqual(second.created_reviews, [])
        self.assertEqual(len(second.updated_issue_comments), 1)
        self.assertIn("3 deduplicated", second.updated_issue_comments[0][1])

    def test_max_inline_cap_and_validation(self) -> None:
        report = _sample_ai_report()
        t = _FakePRTransport()
        res = publish_pr_review(report, "owner/repo", 1, client=t, max_inline=1, dry_run=False)
        self.assertEqual(res["inline_posted_count"], 1)
        self.assertEqual(len(t.created_reviews[0][1]), 1)

        with self.assertRaises(GitHubPublishError):
            publish_pr_review(report, "bad/repo/extra", 1, dry_run=True)
        with self.assertRaises(GitHubPublishError):
            publish_pr_review(report, "owner/repo", True, dry_run=True)  # type: ignore[arg-type]
        with self.assertRaises(GitHubPublishError):
            publish_pr_review({"head_sha": "short"}, "owner/repo", 1, dry_run=True)
        with self.assertRaises(GitHubPublishError):
            GitHubPRClient("tok", api_base="http://example.com")

    def test_fingerprint_is_deterministic_and_whitespace_normalized(self) -> None:
        fp1 = compute_fingerprint({"source": "ai", "rule_id": "security", "path": "a.py", "line": 3, "summary": "SQL  injection"})
        fp2 = compute_fingerprint({"source": "ai", "rule_id": "security", "path": "a.py", "line": 3, "summary": "sql injection"})
        self.assertEqual(fp1, fp2)
        self.assertEqual(len(fp1), 16)

    def test_loopback_http_client_posts_comment_event_denies_redirect_and_hides_token(self) -> None:
        seen_requests: list[tuple[str, str, dict | None]] = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def do_GET(self):
                if self.path.startswith("/redirect"):
                    self.send_response(302)
                    self.send_header("Location", "https://evil.example/steal")
                    self.end_headers()
                    return
                if self.path.startswith("/fail"):
                    self.send_response(403)
                    self.end_headers()
                    self.wfile.write(b'{"message":"forbidden"}')
                    return
                seen_requests.append(("GET", self.path, None))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b"[]")

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                seen_requests.append(("POST", self.path, body))
                self.send_response(201)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"id": 77}).encode("utf-8"))

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            secret_tok = "ghs_test_secret_token_value"
            client = GitHubPRClient(secret_tok, api_base=f"http://127.0.0.1:{port}", timeout=5)
            res = publish_pr_review(_sample_ai_report(), "owner/repo", 5, client=client, dry_run=False)
            self.assertEqual(res["summary_action"], "CREATED")
            self.assertEqual(res["summary_comment_id"], 77)
            review_posts = [p for m, u, p in seen_requests if m == "POST" and u.endswith("/reviews")]
            self.assertEqual(len(review_posts), 1)
            self.assertEqual(review_posts[0]["event"], "COMMENT")

            with self.assertRaisesRegex(GitHubPublishError, "GITHUB_REDIRECT_DENIED"):
                client._request("GET", "/redirect")

            with self.assertRaises(GitHubPublishError) as ctx:
                client._request("GET", "/fail")
            self.assertEqual(str(ctx.exception), "GITHUB_HTTP_403")
            self.assertNotIn(secret_tok, str(ctx.exception))
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_loopback_bypasses_env_proxy_and_normalizes_http_redirect_error(self) -> None:
        with (
            patch.dict("os.environ", {"HTTP_PROXY": "http://198.51.100.1:8080", "HTTPS_PROXY": "http://198.51.100.1:8080"}),
            patch("reviewer.github_pr.urllib.request.build_opener", wraps=urllib.request.build_opener) as build,
        ):
            loopback = GitHubPRClient("ghs_tok", api_base="http://127.0.0.1:9999")
            proxy_handler, _redirect_handler = build.call_args.args
            self.assertIsInstance(proxy_handler, urllib.request.ProxyHandler)
            self.assertEqual(proxy_handler.proxies, {})

        body = io.BytesIO(b"")
        err = urllib.error.HTTPError("https://api.github.com/x", 302, "Found", {}, body)
        with patch.object(loopback._opener, "open", side_effect=err):
            with self.assertRaisesRegex(GitHubPublishError, "GITHUB_REDIRECT_DENIED"):
                loopback._request("GET", "/x")
        self.assertTrue(body.closed)

    def test_cli_pr_publish_dry_run_and_zero_findings_summary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            path.write_text(json.dumps(_sample_ai_report()), encoding="utf-8-sig")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(["pr-publish", "--review", str(path), "--repo", "owner/repo", "--pr", "12"])
            self.assertEqual(rc, 0)
            out = json.loads(buf.getvalue())
            self.assertEqual(out["status"], "DRY_RUN")
            self.assertEqual(out["api_calls"], 0)
            for comment in out["inline_comments_planned"]:
                self.assertNotIn("`verifier\\_kept\\_untested`", comment["body"])
                self.assertNotIn("`static\\_evidence`", comment["body"])

        clean_md = render_sticky_summary({
            "schema_version": "ai-review-v1",
            "status": "COMPLETED",
            "verifier_status": "NOT_NEEDED",
            "base_sha": BASE_SHA,
            "head_sha": HEAD_SHA,
            "findings": [],
        })
        self.assertIn("not proof of defect-free code", clean_md)


if __name__ == "__main__":
    unittest.main()
