"""Optional local Ollama adapter; no network request is made at import time.

The loopback endpoint is fixed. Users must confirm any code transmission via CLI.
A local endpoint does NOT guarantee the selected model never routes to the cloud.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from typing import Any, Callable

ENDPOINT = "http://127.0.0.1:11434/api/generate"
MAX_RESPONSE_BYTES = 64_000
MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,119}$")


class OllamaError(Exception):
    """Safe local provider error without echoing response or request payload."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise OllamaError("redirect_denied")


def _post_local(payload: dict[str, Any], timeout: int) -> dict[str, Any]:
    data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    request = urllib.request.Request(
        ENDPOINT, data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    # Ignore environment proxies; do not follow an HTTP redirect off loopback.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except OllamaError:
        raise
    except urllib.error.HTTPError as exc:
        # HTTPError owns the response body; close it on every path.
        # Python 3.14 warns about implicit cleanup if this is left open.
        code = exc.code
        try:
            exc.close()
        except Exception:
            pass
        # Some urllib/Python paths surface a rejected 3xx as HTTPError.
        # Never collapse this security boundary into an availability error.
        if isinstance(code, int) and 300 <= code < 400:
            raise OllamaError("redirect_denied") from None
        raise OllamaError("local_model_unavailable") from None
    except (OSError, urllib.error.URLError, ValueError):
        raise OllamaError("local_model_unavailable") from None
    if len(body) > MAX_RESPONSE_BYTES:
        raise OllamaError("provider_response_too_large")
    try:
        result = json.loads(body)
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise OllamaError("malformed_provider_response") from None
    if not isinstance(result, dict):
        raise OllamaError("malformed_provider_response")
    return result


@dataclass
class OllamaSession:
    session_id: str
    model: str
    timeout: int
    max_predict: int
    transport: Callable[[dict[str, Any], int], dict[str, Any]]

    def complete(self, *, system: str, prompt: str, max_output_chars: int) -> str:
        if not 100 <= max_output_chars <= 24_000:
            raise OllamaError("invalid_output_limit")
        payload = {
            "model": self.model,
            "system": system,
            "prompt": prompt,
            "format": "json",
            "stream": False,
            "options": {"num_predict": min(self.max_predict, max(128, max_output_chars // 3))},
        }
        try:
            response = self.transport(payload, self.timeout)
        except OllamaError:
            raise
        except Exception:
            # Third-party transports can include sensitive request payloads in exceptions.
            raise OllamaError("local_provider_failure") from None
        if not isinstance(response, dict) or response.get("done") is not True:
            raise OllamaError("incomplete_provider_response")
        result = response.get("response")
        if not isinstance(result, str) or len(result) > max_output_chars:
            raise OllamaError("invalid_generated_output")
        return result


class LocalOllamaBackend:
    """New, stateless requests only; this is not native agent-process isolation."""

    destination = "local"

    def __init__(self, model: str, *, timeout: int = 45, max_predict: int = 1800,
                 transport: Callable[[dict[str, Any], int], dict[str, Any]] | None = None):
        if not isinstance(model, str) or not MODEL.fullmatch(model) or "://" in model or "//" in model:
            raise OllamaError("invalid_model_name")
        if type(timeout) is not int or not 5 <= timeout <= 120:
            raise OllamaError("invalid_timeout")
        if type(max_predict) is not int or not 128 <= max_predict <= 4096:
            raise OllamaError("invalid_predict_budget")
        self.model = model
        self.timeout = timeout
        self.max_predict = max_predict
        self.transport = transport or _post_local

    def new_session(self, role: str) -> OllamaSession:
        if role not in ("contextual", "independent"):
            raise OllamaError("unknown_reviewer_role")
        return OllamaSession(uuid.uuid4().hex, self.model, self.timeout,
                             self.max_predict, self.transport)
