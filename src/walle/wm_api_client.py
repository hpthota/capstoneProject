"""HTTP client for wm_api mock (Phase 5). Pipeline map: ``README.md`` in this package."""

from __future__ import annotations

import json
import os
from typing import Any

import httpx

_DEFAULT_BASE = "http://127.0.0.1:8000"
_MAX_BODY = 48_000


def wm_api_base_url() -> str:
    return (os.environ.get("WM_API_BASE_URL") or _DEFAULT_BASE).rstrip("/")


class WmApiClient:
    """Thin synchronous httpx wrapper with safe error strings (no stack traces to the model)."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        self._base = (base_url or wm_api_base_url()).rstrip("/")
        self._timeout = timeout
        self._client: httpx.Client | None = None

    @property
    def base_url(self) -> str:
        return self._base

    def _client_http(self) -> httpx.Client:
        if self._client is None:
            # Low-level retries for transient connection drops (ConnectError, etc.); not a sleep-based "fix".
            self._client = httpx.Client(
                timeout=self._timeout,
                transport=httpx.HTTPTransport(retries=2),
            )
        return self._client

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None

    def __del__(self) -> None:  # pragma: no cover - best-effort cleanup
        try:
            self.close()
        except Exception:
            pass

    def _truncate(self, text: str) -> str:
        if len(text) <= _MAX_BODY:
            return text
        return text[:_MAX_BODY] + "\n... [truncated]"

    def _error_payload(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_kind: str | None = None,
    ) -> str:
        err: dict[str, Any] = {"ok": False, "error": message}
        if status_code is not None:
            err["status_code"] = status_code
        if error_kind is not None:
            err["error_kind"] = error_kind
        return json.dumps(err)

    def get_json(self, path: str, *, params: dict[str, Any] | None = None) -> str:
        url = f"{self._base}{path}"
        client = self._client_http()
        try:
            r = client.get(url, params=params or None)
        except httpx.TimeoutException:
            return self._error_payload("wm_api request timed out", error_kind="timeout")
        except httpx.RequestError as exc:
            return self._error_payload(
                f"wm_api unreachable: {type(exc).__name__}",
                error_kind="unreachable",
            )

        try:
            body = r.json()
        except json.JSONDecodeError:
            return self._error_payload(
                f"non-json response (status {r.status_code})",
                status_code=r.status_code,
                error_kind="non_json_response",
            )

        if r.status_code >= 400:
            msg = body if isinstance(body, str) else body.get("detail", r.reason_phrase)
            if isinstance(msg, dict):
                msg = json.dumps(msg)
            return self._error_payload(
                str(msg),
                status_code=r.status_code,
                error_kind="http_error",
            )

        return self._truncate(json.dumps(body))

    def post_json(self, path: str, payload: dict[str, Any]) -> str:
        url = f"{self._base}{path}"
        client = self._client_http()
        try:
            r = client.post(url, json=payload)
        except httpx.TimeoutException:
            return self._error_payload("wm_api request timed out", error_kind="timeout")
        except httpx.RequestError as exc:
            return self._error_payload(
                f"wm_api unreachable: {type(exc).__name__}",
                error_kind="unreachable",
            )

        try:
            body = r.json()
        except json.JSONDecodeError:
            return self._error_payload(
                f"non-json response (status {r.status_code})",
                status_code=r.status_code,
                error_kind="non_json_response",
            )

        if r.status_code >= 400:
            msg = body if isinstance(body, str) else body.get("detail", r.reason_phrase)
            if isinstance(msg, dict):
                msg = json.dumps(msg)
            return self._error_payload(
                str(msg),
                status_code=r.status_code,
                error_kind="http_error",
            )

        return self._truncate(json.dumps(body))
