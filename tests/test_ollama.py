"""Fake transport tests; no real loopback HTTP or models."""
from __future__ import annotations
import io
import json
import subprocess
import tempfile
import urllib.error
import urllib.request
import unittest
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from reviewer.ollama import _post_local, _NoRedirect
from reviewer.ollama import LocalOllamaBackend, OllamaError, ENDPOINT
from reviewer.experiment import prepare_packet, run_experiment
from reviewer.cli import main

class LocalAdapterTests(unittest.TestCase):
    def test_actual_loopback_http_transport_against_fake_server(self):
        observed = []
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                observed.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                response = json.dumps({"done": True, "response": '{"findings": []}'}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response)))
                self.end_headers()
                self.wfile.write(response)
            def log_message(self, *args):
                pass
        server = HTTPServer(("127.0.0.1", 0), Handler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            with patch("reviewer.ollama.ENDPOINT", f"http://127.0.0.1:{port}/api/generate"):
                result = _post_local({"model": "gemma4", "prompt": "test", "stream": False}, timeout=5)
            self.assertTrue(result["done"])
            self.assertEqual(observed[0][0], "/api/generate")
            self.assertEqual(observed[0][1]["model"], "gemma4")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

    def test_redirect_handler_rejects_remote_destination(self):
        handler = _NoRedirect()
        request = urllib.request.Request(ENDPOINT)
        with self.assertRaisesRegex(OllamaError, "redirect_denied"):
            handler.redirect_request(
                request, io.BytesIO(), 302, "redirect", {},
                "https://example.com/upload",
            )

    def test_post_local_uses_proxyless_no_redirect_opener(self):
        class RejectingOpener:
            def open(self, request, timeout):
                raise OllamaError("redirect_denied")

        with patch(
            "reviewer.ollama.urllib.request.build_opener",
            return_value=RejectingOpener(),
        ) as build:
            with self.assertRaisesRegex(OllamaError, "redirect_denied"):
                _post_local({"model": "gemma4", "prompt": "test"}, timeout=5)

        self.assertEqual(len(build.call_args.args), 2)
        proxy_handler, redirect_handler = build.call_args.args
        self.assertIsInstance(proxy_handler, urllib.request.ProxyHandler)
        self.assertEqual(proxy_handler.proxies, {})
        self.assertIsInstance(redirect_handler, _NoRedirect)

    def test_http_error_redirect_is_still_denied_and_closed(self):
        response_body = io.BytesIO(b"redirect response")
        redirect = urllib.error.HTTPError(
            ENDPOINT, 302, "redirect", {}, response_body,
        )

        class HTTPErrorOpener:
            def open(self, request, timeout):
                raise redirect

        with patch("reviewer.ollama.urllib.request.build_opener", return_value=HTTPErrorOpener()):
            with self.assertRaisesRegex(OllamaError, "redirect_denied"):
                _post_local({"model": "gemma4", "prompt": "test"}, timeout=5)
        self.assertTrue(response_body.closed)

    def test_fixed_loopback_endpoint(self):
        self.assertEqual(ENDPOINT, "http://127.0.0.1:11434/api/generate")

    def test_requires_model_and_bounded_options(self):
        for model in ("", "http://evil.com", "--attack", "test model", "x"*121):
            with self.assertRaises(OllamaError):
                LocalOllamaBackend(model)
        with self.assertRaises(OllamaError):
            LocalOllamaBackend("gemma4", timeout=900)

    def test_deeply_nested_http_response_is_sanitized(self):
        for body in (
            b"[" * 10_000 + b"0" + b"]" * 10_000,
            b'{"a":' + b"[" * 10_000 + b"0" + b"]" * 10_000 + b"}",
        ):
            class FakeResponse:
                def __init__(self, payload_bytes):
                    self._payload_bytes = payload_bytes

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

                def read(self, _limit):
                    return self._payload_bytes

            class FakeOpener:
                def __init__(self, payload_bytes):
                    self._payload_bytes = payload_bytes

                def open(self, request, timeout):
                    return FakeResponse(self._payload_bytes)

            with patch("reviewer.ollama.urllib.request.build_opener", return_value=FakeOpener(body)):
                if body.startswith(b"["):
                    # Rejected by RecursionError (3.11/3.12) or non-dict shape check (3.14+).
                    with self.assertRaisesRegex(OllamaError, "malformed_provider_response"):
                        _post_local({"model": "gemma4", "prompt": "test"}, timeout=5)
                else:
                    # 3.14 parses the nested list inside the dict; complete() still rejects missing done=True.
                    backend = LocalOllamaBackend("gemma4")
                    session = backend.new_session("contextual")
                    with self.assertRaisesRegex(
                        OllamaError,
                        r"^(malformed_provider_response|incomplete_provider_response)$",
                    ):
                        session.complete(system="Rule", prompt="Diff", max_output_chars=1000)

    def test_fresh_requests_have_no_old_messages(self):
        calls=[]
        def transport(body, timeout):
            calls.append(body)
            return {"done":True,"response":"{\"findings\": []}"}
        backend=LocalOllamaBackend("gemma4:latest", transport=transport)
        first=backend.new_session("contextual")
        second=backend.new_session("independent")
        self.assertNotEqual(first.session_id, second.session_id)
        for session in (first,second):
            self.assertEqual(session.complete(system="Rule",prompt="Diff",max_output_chars=1000), '{"findings": []}')
        self.assertEqual(len(calls),2)
        self.assertTrue(all(c["format"]=="json" and c["stream"] is False for c in calls))
        self.assertTrue(all("context" not in c and "messages" not in c for c in calls))

    def test_incomplete_response_fails(self):
        backend=LocalOllamaBackend("gemma4",transport=lambda *args:{"done":False,"response":"{}"})
        with self.assertRaisesRegex(OllamaError,"incomplete"):
            backend.new_session("contextual").complete(system="x",prompt="x",max_output_chars=1000)

    def test_transport_exceptions_sanitized(self):
        def bad(*args):
            raise RuntimeError("token sk-THISSHOULDNOTAPPEARINREPORT123456789")
        backend=LocalOllamaBackend("gemma4",transport=bad)
        with self.assertRaises(OllamaError) as ctx:
            backend.new_session("contextual").complete(system="x",prompt="x",max_output_chars=1000)
        self.assertNotIn("sk-",str(ctx.exception))

    def test_cli_consent_runs_only_mocked_local_model(self):
        with tempfile.TemporaryDirectory() as root:
            repo = Path(root)
            def git(*args):
                subprocess.run(["git", "-C", str(repo), *args],
                               check=True, capture_output=True)
            git("init", "-q")
            git("config", "user.email", "test@example.test")
            git("config", "user.name", "Test")
            (repo / "app.py").write_text("x=1\n")
            git("add", ".")
            git("commit", "-qm", "base")
            (repo / "app.py").write_text("x=1\ny=2\n")
            git("add", ".")
            git("commit", "-qm", "head")
            received = []
            def fake_transport(payload, timeout):
                received.append(payload)
                return {"done":True,"response":'{"findings":[{"path":"app.py","line":2,"severity":"low","category":"other","summary":"Review this line","rationale":"May need tests"}]}' }
            factory = lambda model, timeout: LocalOllamaBackend(model, timeout=timeout, transport=fake_transport)
            stdout = StringIO()
            with patch("reviewer.cli.LocalOllamaBackend", factory):
                with redirect_stdout(stdout):
                    code = main(["ai-review-local", "--repo", str(repo), "--model", "gemma4",
                                 "--confirm-share-with-local-model"])
            self.assertEqual(code, 0)
            self.assertEqual(len(received), 1)
            report = json.loads(stdout.getvalue())
            self.assertEqual(report["status"], "COMPLETED")
            self.assertEqual(report["findings"][0]["verification_status"], "unverified")

    def test_cli_no_consent_no_model_call(self):
        stderr=StringIO()
        with redirect_stderr(stderr):
            status=main(["ai-review-local","--repo",".","--model","gemma4"])
        self.assertEqual(status, 2)
        self.assertIn("local_code_share_not_authorized",stderr.getvalue())

if __name__=="__main__":unittest.main()
