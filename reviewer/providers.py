"""BYOK provider adapters using Python standard library only.

No network request occurs at import time. Redirects are denied so credentials
never leak cross-origin, HTTPError bodies are always closed, and exceptions are
sanitized so API keys and source code are never echoed.
"""
from __future__ import annotations

import ipaddress
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Literal, Protocol

from .ollama import LocalOllamaBackend

ANTHROPIC_ENDPOINT = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
DEFAULT_OPENAI_COMPAT_BASE = "https://api.openai.com/v1"
MAX_RESPONSE_BYTES = 128_000
MAX_OUTPUT_CHARS = 24_000
# Hidden reasoning counts against the output limit; visible text is capped by max_output_chars.
EXTERNAL_MAX_TOKENS = 16_000
LOCAL_MAX_TOKENS = 2_048


class ProviderError(Exception):
    """Sanitized provider error without API keys, headers, or request payloads."""


class TextModelClient(Protocol):
    destination: Literal["local", "external"]
    provider_name: str
    model: str

    def complete(self, *, system: str, prompt: str, max_output_chars: int) -> str:
        """Send a fresh stateless review request and return text output."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ProviderError("redirect_denied")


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


def _validate_endpoint(url: str, *, allow_http_loopback: bool = True) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme == "https" and parsed.netloc:
        return url
    if allow_http_loopback and parsed.scheme == "http" and _is_loopback_host(parsed.hostname):
        return url
    raise ProviderError("insecure_provider_endpoint")


def _post_json(
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any],
    timeout: int,
    *,
    allow_http_loopback: bool = True,
) -> dict[str, Any]:
    _validate_endpoint(url, allow_http_loopback=allow_http_loopback)
    body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    # Never follow redirects: credentials and source code must not cross origins.
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}) if _is_loopback_host(urllib.parse.urlparse(url).hostname) else urllib.request.ProxyHandler(),
        _NoRedirect(),
    )
    try:
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read(MAX_RESPONSE_BYTES + 1)
    except ProviderError:
        raise
    except urllib.error.HTTPError as exc:
        code = exc.code
        try:
            exc.close()
        except Exception:
            pass
        if isinstance(code, int) and 300 <= code < 400:
            raise ProviderError("redirect_denied") from None
        if code in (401, 403):
            raise ProviderError("provider_auth_failed") from None
        if code == 429:
            raise ProviderError("provider_rate_limited") from None
        raise ProviderError("provider_http_error") from None
    except (TimeoutError,):
        raise ProviderError("provider_timeout") from None
    except (OSError, urllib.error.URLError, ValueError) as exc:
        if isinstance(getattr(exc, "reason", None), TimeoutError):
            raise ProviderError("provider_timeout") from None
        raise ProviderError("provider_unavailable") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ProviderError("provider_response_too_large")
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise ProviderError("malformed_provider_response") from None
    if not isinstance(data, dict):
        raise ProviderError("malformed_provider_response")
    return data


def _extract_api_key(api_key: str | None, env_name: str) -> str:
    value = api_key if api_key is not None else os.getenv(env_name, "")
    if not isinstance(value, str) or not value.strip():
        raise ProviderError("missing_api_key")
    return value.strip()


def _validate_common(model: str, timeout: int, max_tokens: int) -> None:
    if not isinstance(model, str) or not model.strip() or len(model) > 128:
        raise ProviderError("invalid_model_name")
    if type(timeout) is not int or not 5 <= timeout <= 180:
        raise ProviderError("invalid_timeout")
    if type(max_tokens) is not int or not 128 <= max_tokens <= 32_000:
        raise ProviderError("invalid_token_budget")


TransportFn = Callable[[str, dict[str, str], dict[str, Any], int], dict[str, Any]]


class AnthropicProvider:
    """Stateless Anthropic Messages API adapter (BYOK via ANTHROPIC_API_KEY)."""

    destination: Literal["local", "external"] = "external"
    provider_name = "anthropic"

    def __init__(
        self,
        model: str,
        *,
        api_key: str | None = None,
        api_key_env: str = "ANTHROPIC_API_KEY",
        timeout: int = 60,
        max_tokens: int = EXTERNAL_MAX_TOKENS,
        transport: TransportFn | None = None,
    ) -> None:
        _validate_common(model, timeout, max_tokens)
        self.model = model.strip()
        self.timeout = timeout
        self.max_tokens = max_tokens
        self._api_key = _extract_api_key(api_key, api_key_env)
        self._transport = transport or _post_json

    def complete(self, *, system: str, prompt: str, max_output_chars: int) -> str:
        if type(max_output_chars) is not int or not 100 <= max_output_chars <= MAX_OUTPUT_CHARS:
            raise ProviderError("invalid_output_limit")
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "x-api-key": self._api_key,
            "anthropic-version": ANTHROPIC_VERSION,
        }
        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": prompt}],
        }
        try:
            resp = self._transport(ANTHROPIC_ENDPOINT, headers, payload, self.timeout)
        except ProviderError:
            raise
        except Exception:
            raise ProviderError("provider_failure") from None
        content = resp.get("content")
        if not isinstance(content, list):
            raise ProviderError("malformed_provider_response")
        parts = [
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str)
        ]
        text = "".join(parts)
        if not text or len(text) > max_output_chars:
            raise ProviderError("invalid_generated_output")
        return text


class OpenAICompatProvider:
    """Stateless OpenAI-compatible Chat Completions adapter (OpenAI, OpenRouter, vLLM)."""

    provider_name = "openai-compat"

    def __init__(
        self,
        model: str,
        *,
        base_url: str = DEFAULT_OPENAI_COMPAT_BASE,
        api_key: str | None = None,
        api_key_env: str = "OPENAI_API_KEY",
        timeout: int = 60,
        max_tokens: int | None = None,
        transport: TransportFn | None = None,
    ) -> None:
        endpoint = base_url.rstrip("/") + "/chat/completions"
        _validate_endpoint(endpoint, allow_http_loopback=True)
        parsed = urllib.parse.urlparse(endpoint)
        is_local = parsed.scheme == "http" and _is_loopback_host(parsed.hostname)
        self.destination: Literal["local", "external"] = "local" if is_local else "external"
        if max_tokens is None:
            max_tokens = LOCAL_MAX_TOKENS if is_local else EXTERNAL_MAX_TOKENS
        _validate_common(model, timeout, max_tokens)
        self._is_openai = parsed.hostname == "api.openai.com"
        self.model = model.strip()
        self.endpoint = endpoint
        self.timeout = timeout
        self.max_tokens = max_tokens
        self._api_key = (
            api_key.strip() if isinstance(api_key, str) and api_key.strip()
            else os.getenv(api_key_env, "").strip()
        )
        if self.destination == "external" and not self._api_key:
            raise ProviderError("missing_api_key")
        self._transport = transport or _post_json

    def complete(self, *, system: str, prompt: str, max_output_chars: int) -> str:
        if type(max_output_chars) is not int or not 100 <= max_output_chars <= MAX_OUTPUT_CHARS:
            raise ProviderError("invalid_output_limit")
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        }
        if self._is_openai:
            # OpenAI reasoning models reject max_tokens and non-default temperature.
            payload["max_completion_tokens"] = self.max_tokens
        else:
            payload.update(max_tokens=self.max_tokens, temperature=0)
        try:
            resp = self._transport(self.endpoint, headers, payload, self.timeout)
        except ProviderError:
            raise
        except Exception:
            raise ProviderError("provider_failure") from None
        choices = resp.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ProviderError("malformed_provider_response")
        message = choices[0].get("message")
        text = message.get("content") if isinstance(message, dict) else None
        if not isinstance(text, str) or not text or len(text) > max_output_chars:
            raise ProviderError("invalid_generated_output")
        return text


class OllamaProvider:
    """Thin adapter exposing LocalOllamaBackend via the TextModelClient protocol."""

    destination: Literal["local", "external"] = "local"
    provider_name = "ollama"

    def __init__(self, model: str, *, timeout: int = 60, max_predict: int = 2048, backend: LocalOllamaBackend | None = None) -> None:
        self.model = model
        self._backend = backend or LocalOllamaBackend(model, timeout=timeout, max_predict=max_predict)

    def complete(self, *, system: str, prompt: str, max_output_chars: int) -> str:
        session = self._backend.new_session("independent")
        return session.complete(system=system, prompt=prompt, max_output_chars=max_output_chars)


def build_provider(
    provider: str,
    model: str,
    *,
    base_url: str | None = None,
    api_key_env: str | None = None,
    timeout: int = 60,
) -> TextModelClient:
    if provider == "anthropic":
        return AnthropicProvider(model, api_key_env=api_key_env or "ANTHROPIC_API_KEY", timeout=timeout)
    if provider == "openai-compat":
        return OpenAICompatProvider(
            model,
            base_url=base_url or DEFAULT_OPENAI_COMPAT_BASE,
            api_key_env=api_key_env or "OPENAI_API_KEY",
            timeout=timeout,
        )
    if provider == "ollama":
        return OllamaProvider(model, timeout=timeout)
    raise ProviderError("unknown_provider")
