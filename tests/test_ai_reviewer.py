"""Offline unit and integration tests for context_builder, providers, and ai_reviewer."""
from __future__ import annotations

import io
import json
import subprocess
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from reviewer.ai_reviewer import format_ai_review_markdown, run_ai_review, run_chunked_ai_review
from reviewer.cli import main
from reviewer.context_builder import build_review_chunks, build_review_context, split_diff_by_file
from reviewer.experiment import ExperimentBlocked
from reviewer.policy import TaskPolicy
from reviewer.providers import (
    AnthropicProvider,
    OpenAICompatProvider,
    ProviderError,
    _NoRedirect,
    _post_json,
)


class FakeClient:
    def __init__(self, responses: list[str | Exception], *, destination: str = "external", provider_name: str = "anthropic", model: str = "fake-model"):
        self.responses = list(responses)
        self.calls: list[tuple[str, str]] = []
        self.destination = destination
        self.provider_name = provider_name
        self.model = model

    def complete(self, *, system: str, prompt: str, max_output_chars: int) -> str:
        self.calls.append((system, prompt))
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class ContextAndAIReviewerTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.repo = Path(td.name)
        self.git("init", "-b", "main", "-q")
        self.git("config", "user.email", "qa@example.invalid")
        self.git("config", "user.name", "QA")
        (self.repo / "AGENTS.md").write_text("Always validate external inputs.\n", encoding="utf-8")
        (self.repo / "app.py").write_text("def greet(name):\n    return 'hi ' + name\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.base = self.git("rev-parse", "HEAD").decode().strip()
        (self.repo / "app.py").write_text(
            "import subprocess\n"
            "def greet(name):\n"
            "    return 'hi ' + name\n"
            "def run_cmd(user_arg):\n"
            "    return subprocess.check_output(user_arg, shell=True)\n",
            encoding="utf-8",
        )
        self.git("add", "app.py")
        self.git("commit", "-qm", "add run_cmd")
        self.head = self.git("rev-parse", "HEAD").decode().strip()

    def git(self, *args: str) -> bytes:
        return subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True).stdout

    def test_context_builder_loads_guidance_hunks_and_static_findings(self):
        policy = TaskPolicy((), (), ("Reject untrusted shell arguments",), ("No shell=True",))
        ctx = build_review_context(self.repo, scope="commit", base=self.base, head=self.head, policy=policy)
        self.assertEqual(ctx.changed_paths, ("app.py",))
        self.assertEqual([n for n, _ in ctx.guidance], ["AGENTS.md"])
        self.assertIn("Always validate external inputs.", ctx.guidance[0][1])
        self.assertTrue(any(f["rule_id"] == "PY001" for f in ctx.static_findings))
        self.assertTrue(ctx.file_context)
        meta = ctx.metadata()
        self.assertEqual(meta["model_calls"], 0)
        self.assertNotIn("subprocess.check_output", json.dumps(meta))

    def test_context_builder_worktree_scopes_and_untracked_notice(self):
        (self.repo / "app.py").write_text("import os\nos.getenv('X')\n", encoding="utf-8")
        (self.repo / "untracked.py").write_text("print('hi')\n", encoding="utf-8")
        ctx = build_review_context(self.repo, scope="worktree")
        self.assertEqual(ctx.changed_paths, ("app.py",))
        self.assertEqual(ctx.untracked_paths, ("untracked.py",))
        self.assertNotIn("print('hi')", ctx.diff_text)

    def test_context_builder_blocks_secret_material_before_model_call(self):
        fake_tok = "github_pat_" + "A1b2" * 6
        (self.repo / "secret.env").write_text(f"TOKEN={fake_tok}\n", encoding="utf-8")
        self.git("add", "secret.env")
        self.git("commit", "-qm", "secret")
        with self.assertRaisesRegex(ExperimentBlocked, "detected_sensitive_material"):
            build_review_context(self.repo, scope="commit", base=self.head, head="HEAD")

    def test_external_provider_requires_explicit_confirm_upload(self):
        ctx = build_review_context(self.repo, scope="commit", base=self.base, head=self.head)
        client = FakeClient([], destination="external")
        with self.assertRaisesRegex(ExperimentBlocked, "external_code_upload_not_authorized"):
            run_ai_review(ctx, client, confirm_upload=False)
        self.assertEqual(client.calls, [])

    def test_finder_verifier_grounder_keeps_real_bug_drops_fp_and_rejects_ungrounded(self):
        ctx = build_review_context(self.repo, scope="commit", base=self.base, head=self.head)
        finder_json = json.dumps({
            "findings": [
                {
                    "path": "app.py", "line": 5, "severity": "high", "category": "security",
                    "summary": "Command injection via shell=True",
                    "rationale": "user_arg flows directly into subprocess shell=True",
                },
                {
                    "path": "app.py", "line": 4, "severity": "low", "category": "other",
                    "summary": "Minor naming nit",
                    "rationale": "Could rename helper function",
                },
                {
                    "path": "nonexistent.py", "line": 99, "severity": "high", "category": "correctness",
                    "summary": "Hallucinated finding",
                    "rationale": "Invented location not in diff",
                },
            ]
        })
        verifier_json = json.dumps({
            "verdicts": [
                {"index": 0, "verdict": "keep", "confidence": "high", "reason": "Confirmed user_arg passed to shell=True on line 5"},
                {"index": 1, "verdict": "drop", "confidence": "high", "reason": "Style nit, not a defect"},
            ]
        })
        client = FakeClient([finder_json, verifier_json])
        report = run_ai_review(ctx, client, confirm_upload=True)
        self.assertEqual(report["status"], "COMPLETED")
        self.assertEqual(report["verifier_status"], "COMPLETED")
        self.assertEqual(report["model_calls"], 2)
        self.assertEqual(report["rejected_ungrounded_count"], 1)
        self.assertEqual(report["dropped_by_verifier_count"], 1)
        self.assertEqual(len(report["findings"]), 1)
        self.assertEqual(report["findings"][0]["path"], "app.py")
        self.assertEqual(report["findings"][0]["line"], 5)
        self.assertEqual(report["findings"][0]["verification_status"], "verifier_kept_untested")
        self.assertTrue(report["location_grounding_verified"])
        self.assertFalse(report["semantic_correctness_verified"])
        self.assertFalse(report["merge_authorized"])
        md = format_ai_review_markdown(report)
        self.assertIn("Command injection via shell=True", md)
        self.assertIn("1 dropped by verifier, 1 rejected ungrounded", md)

    def test_verifier_failure_degrades_honestly_to_partial_unverified(self):
        ctx = build_review_context(self.repo, scope="commit", base=self.base, head=self.head)
        finder_json = "```json\n" + json.dumps({
            "findings": [{
                "path": "app.py", "line": 5, "severity": "high", "category": "security",
                "summary": "Shell injection", "rationale": "shell=True on user_arg",
            }]
        }) + "\n```"
        client = FakeClient([finder_json, ProviderError("provider_timeout")])
        report = run_ai_review(ctx, client, confirm_upload=True)
        self.assertEqual(report["status"], "PARTIAL")
        self.assertEqual(report["verifier_status"], "FAILED_UNVERIFIED")
        self.assertEqual(report["verifier_error_detail"], "provider_timeout")
        self.assertEqual(report["findings"][0]["verification_status"], "unverified")

    def test_finder_failure_exposes_sanitized_error_detail_without_leaking_secrets(self):
        ctx = build_review_context(self.repo, scope="commit", base=self.base, head=self.head)
        for err, expected in (
            (ProviderError("provider_rate_limited"), "provider_rate_limited"),
            (ProviderError("secret sk-proj-SUPERSECRET123456"), "provider_error"),
            (json.JSONDecodeError("bad", "secret_body", 0), "invalid_model_response_json"),
            (RuntimeError("sk-proj-DO_NOT_LEAK"), "unexpected_failure"),
        ):
            with self.subTest(expected=expected):
                class FailingClient:
                    destination = "external"
                    provider_name = "fake"
                    model = "fake-model"
                    def complete(self, *, system, prompt, max_output_chars):
                        raise err

                report = run_ai_review(ctx, FailingClient(), confirm_upload=True)
                self.assertEqual(report["status"], "FAILED")
                self.assertEqual(report["error_code"], "finder_provider_or_parse_failure")
                self.assertEqual(report["error_detail"], expected)
                dumped = json.dumps(report)
                self.assertNotIn("SUPERSECRET", dumped)
                self.assertNotIn("DO_NOT_LEAK", dumped)
                self.assertNotIn("secret_body", dumped)

    def test_chunked_review_preserves_error_detail(self):
        from reviewer.ai_reviewer import run_chunked_ai_review

        ctx = build_review_context(self.repo, scope="commit", base=self.base, head=self.head)

        class TimeoutClient:
            destination = "external"
            provider_name = "fake"
            model = "fake-model"
            def complete(self, *, system, prompt, max_output_chars):
                raise ProviderError("provider_timeout")

        report = run_chunked_ai_review(
            [ctx, ctx],
            TimeoutClient(),
            confirm_upload=True,
        )
        self.assertEqual(report["status"], "FAILED")
        self.assertEqual(report["error_code"], "finder_provider_or_parse_failure")
        self.assertEqual(report["error_detail"], "provider_timeout")

    def test_no_verifier_flag_makes_single_model_call(self):
        ctx = build_review_context(self.repo, scope="commit", base=self.base, head=self.head)
        finder_json = json.dumps({"findings": [{
            "path": "app.py", "line": 5, "severity": "medium", "category": "security",
            "summary": "Review shell=True", "rationale": "Check input sanitization",
        }]})
        client = FakeClient([finder_json])
        report = run_ai_review(ctx, client, verify_findings=False, confirm_upload=True)
        self.assertEqual(report["status"], "COMPLETED")
        self.assertEqual(report["verifier_status"], "SKIPPED")
        self.assertEqual(report["model_calls"], 1)
        self.assertEqual(report["findings"][0]["verification_status"], "unverified")

    def test_cli_plan_mode_and_consent_enforcement(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = main(["ai-review", "--repo", str(self.repo), "--base", self.base, "--head", self.head,
                       "--provider", "anthropic", "--model", "fake-model", "--plan"])
        self.assertEqual(rc, 0)
        plan = json.loads(out.getvalue())
        self.assertEqual(plan["status"], "PLAN_ONLY")
        self.assertEqual(plan["model_calls"], 0)
        self.assertNotIn("subprocess.check_output", out.getvalue())

        # Live mocked CLI run without --confirm-upload is blocked
        err = io.StringIO()
        fake = FakeClient([], destination="external")
        with patch("reviewer.cli.build_provider", return_value=fake), redirect_stderr(err):
            rc = main(["ai-review", "--repo", str(self.repo), "--base", self.base, "--head", self.head,
                       "--provider", "anthropic", "--model", "fake-model"])
        self.assertEqual(rc, 2)
        self.assertIn("external_code_upload_not_authorized", err.getvalue())

        # Live mocked CLI run with --confirm-upload succeeds
        out2 = io.StringIO()
        fake2 = FakeClient([json.dumps({"findings": []})], destination="external")
        with patch("reviewer.cli.build_provider", return_value=fake2), redirect_stdout(out2):
            rc = main(["ai-review", "--repo", str(self.repo), "--base", self.base, "--head", self.head,
                       "--provider", "anthropic", "--model", "fake-model", "--confirm-upload", "--format", "json"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out2.getvalue())["status"], "COMPLETED")

    def test_split_and_chunk_large_multifile_diff_with_full_secret_check(self):
        # Create a 3-file commit whose combined diff exceeds max_context_chars=900.
        for name in ("part_a.py", "part_b.py", "part_c.py"):
            (self.repo / name).write_text("x = 0\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "base-multi")
        base_m = self.git("rev-parse", "HEAD").decode().strip()

        for name in ("part_a.py", "part_b.py", "part_c.py"):
            body = "".join(f"val_{i} = {i}\n" for i in range(28))
            (self.repo / name).write_text(body, encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "head-multi")
        head_m = self.git("rev-parse", "HEAD").decode().strip()

        chunks, total = build_review_chunks(
            self.repo, scope="commit", base=base_m, head=head_m, max_context_chars=900, max_chunks=2,
        )
        self.assertGreaterEqual(total, 3)
        self.assertEqual(len(chunks), 2)
        for ch in chunks:
            self.assertEqual(ch.base_sha, base_m)
            self.assertEqual(ch.head_sha, head_m)
            blocks = split_diff_by_file(ch.diff_text, ch.changed_paths)
            self.assertTrue(len(blocks) >= 1)

        # Verify chunked review merges findings, reports honest PARTIAL when chunks are skipped.
        p0 = chunks[0].changed_paths[0]
        p1 = chunks[1].changed_paths[0]
        fake = FakeClient([
            json.dumps({"findings": [{
                "path": p0, "line": 1, "severity": "high", "category": "correctness",
                "summary": "Issue in chunk 0", "rationale": "Concrete defect in chunk 0",
            }]}),
            json.dumps({"verdicts": [{"index": 0, "verdict": "keep", "confidence": "high", "reason": "real"}]}),
            json.dumps({"findings": [{
                "path": p1, "line": 1, "severity": "medium", "category": "correctness",
                "summary": "Issue in chunk 1", "rationale": "Concrete defect in chunk 1",
            }]}),
            json.dumps({"verdicts": [{"index": 0, "verdict": "keep", "confidence": "medium", "reason": "real"}]}),
        ])
        res = run_chunked_ai_review(chunks, fake, total_chunks=total, confirm_upload=True)
        self.assertEqual(res["status"], "PARTIAL")
        self.assertEqual(res["chunks_reviewed"], 2)
        self.assertEqual(res["chunks_total"], total)
        self.assertEqual(res["chunks_skipped_budget"], total - 2)
        self.assertEqual(len(res["findings"]), 2)
        self.assertEqual(res["model_calls"], 4)

        # Secret placed in the LAST file must still block BEFORE any chunk is returned.
        (self.repo / "part_c.py").write_text("KEY = 'ghp_" + "Z" * 36 + "'\n", encoding="utf-8")
        self.git("add", "part_c.py")
        self.git("commit", "-qm", "secret-in-last")
        sec_head = self.git("rev-parse", "HEAD").decode().strip()
        with self.assertRaisesRegex(ExperimentBlocked, "detected_sensitive_material"):
            build_review_chunks(
                self.repo, scope="commit", base=base_m, head=sec_head, max_context_chars=900, max_chunks=1,
            )


class ProviderAdapterTests(unittest.TestCase):
    def test_anthropic_provider_request_and_response(self):
        captured = {}
        def fake_transport(url, headers, payload, timeout):
            captured.update({"url": url, "headers": headers, "payload": payload})
            return {"content": [{"type": "text", "text": '{"findings":[]}'}]}
        p = AnthropicProvider("claude-test", api_key="sk-ant-test-key", transport=fake_transport)
        text = p.complete(system="sys", prompt="usr", max_output_chars=1000)
        self.assertEqual(text, '{"findings":[]}')
        self.assertEqual(captured["url"], "https://api.anthropic.com/v1/messages")
        self.assertEqual(captured["headers"]["x-api-key"], "sk-ant-test-key")
        self.assertEqual(captured["payload"]["model"], "claude-test")
        self.assertEqual(captured["payload"]["max_tokens"], 16_000)

        def openai_payload(base_url: str) -> dict:
            def transport(_url, _headers, payload, _timeout):
                captured["payload"] = payload
                return {"choices": [{"message": {"content": '{"findings":[]}'}}]}

            OpenAICompatProvider("m", base_url=base_url, api_key="k", transport=transport).complete(
                system="s", prompt="p", max_output_chars=1000
            )
            return captured["payload"]

        official = openai_payload("https://api.openai.com/v1")
        self.assertEqual(official["max_completion_tokens"], 16_000)
        self.assertNotIn("max_tokens", official)
        self.assertNotIn("temperature", official)
        self.assertEqual(openai_payload("https://example.com/v1")["max_tokens"], 16_000)
        self.assertEqual(openai_payload("http://127.0.0.1:8000/v1")["max_tokens"], 2_048)

    def test_openai_compat_rejects_insecure_remote_http_and_allows_loopback(self):
        with self.assertRaisesRegex(ProviderError, "insecure_provider_endpoint"):
            OpenAICompatProvider("gpt-test", base_url="http://example.com/v1", api_key="k")
        local = OpenAICompatProvider(
            "local-model", base_url="http://127.0.0.1:8080/v1",
            transport=lambda *a: {"choices": [{"message": {"content": '{"findings":[]}'}}]},
        )
        self.assertEqual(local.destination, "local")
        self.assertEqual(local.complete(system="s", prompt="p", max_output_chars=1000), '{"findings":[]}')

    def test_provider_errors_never_leak_api_keys(self):
        secret = "sk-ant-SECRETVALUE1234567890"
        def exploding(*args):
            raise RuntimeError(f"auth failed for {secret}")
        p = AnthropicProvider("claude-test", api_key=secret, transport=exploding)
        with self.assertRaises(ProviderError) as ctx:
            p.complete(system="s", prompt="p", max_output_chars=1000)
        self.assertNotIn(secret, str(ctx.exception))

    def test_post_json_denies_redirects_and_closes_http_error(self):
        with self.assertRaisesRegex(ProviderError, "redirect_denied"):
            _NoRedirect().redirect_request(None, io.BytesIO(), 302, "Found", {}, "https://evil.invalid")
        body = io.BytesIO(b"error")
        err = urllib.error.HTTPError("https://api.anthropic.com/v1/messages", 302, "Found", {}, body)
        class Opener:
            def open(self, req, timeout):
                raise err
        with patch("reviewer.providers.urllib.request.build_opener", return_value=Opener()):
            with self.assertRaisesRegex(ProviderError, "redirect_denied"):
                _post_json("https://api.anthropic.com/v1/messages", {}, {}, 10)
        self.assertTrue(body.closed)

    def test_missing_api_key_blocks(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(ProviderError, "missing_api_key"):
                AnthropicProvider("claude-test")
            with self.assertRaisesRegex(ProviderError, "missing_api_key"):
                OpenAICompatProvider("gpt-test")


if __name__ == "__main__":
    unittest.main()
