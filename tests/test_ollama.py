"""Fake transport tests; no real loopback HTTP or models."""
from __future__ import annotations
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from reviewer.ollama import LocalOllamaBackend, OllamaError, ENDPOINT
from reviewer.experiment import prepare_packet, run_experiment
from reviewer.cli import main

class LocalAdapterTests(unittest.TestCase):
    def test_fixed_loopback_endpoint(self):
        self.assertEqual(ENDPOINT, "http://127.0.0.1:11434/api/generate")

    def test_requires_model_and_bounded_options(self):
        for model in ("", "http://evil.com", "--attack", "test model", "x"*121):
            with self.assertRaises(OllamaError):
                LocalOllamaBackend(model)
        with self.assertRaises(OllamaError):
            LocalOllamaBackend("gemma4", timeout=900)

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

    def test_cli_no_consent_no_model_call(self):
        stderr=StringIO()
        with redirect_stderr(stderr):
            status=main(["ai-review-local","--repo",".","--model","gemma4"])
        self.assertEqual(status, 2)
        self.assertIn("local_code_share_not_authorized",stderr.getvalue())

if __name__=="__main__":unittest.main()
