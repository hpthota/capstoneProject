"""OpenAI Chat Completions wrapper (planner and injectable completers). Pipeline map: ``README.md`` in this package."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Protocol, Sequence

from .local_secrets import bootstrap_openai_env_from_streamlit_secrets


# ---------------------------------------------------------------------------
# Token usage tracking
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TokenUsage:
    """Token counts from a single OpenAI completion call."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    def to_dict(self) -> dict[str, int]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
        }


_EMPTY_USAGE = TokenUsage()


@dataclass(frozen=True)
class CompletionResult:
    """Text + token usage from a completion call."""

    text: str
    usage: TokenUsage


# ---------------------------------------------------------------------------
# Protocol (unchanged signature for backward compat)
# ---------------------------------------------------------------------------


class ChatCompleter(Protocol):
    """Protocol for tests: inject a fake completer."""

    def complete(
        self,
        *,
        messages: Sequence[dict[str, str]],
        model: str,
        temperature: float,
    ) -> str: ...


class OpenAIChatClient:
    """Thin OpenAI Chat Completions wrapper (official SDK)."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        if api_key is None:
            bootstrap_openai_env_from_streamlit_secrets()
        self._api_key = api_key if api_key is not None else os.environ.get("OPENAI_API_KEY")
        self._model = model if model is not None else os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        self._base_url = base_url if base_url is not None else os.environ.get("OPENAI_BASE_URL")
        self._timeout = timeout
        self._openai_sdk: Any | None = None
        self._last_usage: TokenUsage = _EMPTY_USAGE

    @property
    def model(self) -> str:
        return self._model

    @property
    def last_usage(self) -> TokenUsage:
        """Token usage from the most recent ``complete`` call."""
        return self._last_usage

    def _ensure_client(self) -> Any:
        if not self._api_key:
            bootstrap_openai_env_from_streamlit_secrets()
            self._api_key = os.environ.get("OPENAI_API_KEY")
        if not self._api_key:
            raise RuntimeError(
                "OPENAI_API_KEY is not set. Export it, or set a real key in .streamlit/secrets.toml "
                "(replace the sk-... placeholder)."
            )
        from openai import OpenAI

        kwargs: dict[str, Any] = {"api_key": self._api_key, "timeout": self._timeout}
        if self._base_url:
            kwargs["base_url"] = self._base_url
        if self._openai_sdk is None:
            self._openai_sdk = OpenAI(**kwargs)
        return self._openai_sdk

    def _extract_usage(self, resp: Any) -> TokenUsage:
        """Safely extract token usage from an OpenAI response object."""
        usage = getattr(resp, "usage", None)
        if usage is None:
            return _EMPTY_USAGE
        return TokenUsage(
            prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
            total_tokens=getattr(usage, "total_tokens", 0) or 0,
        )

    def complete(
        self,
        *,
        messages: Sequence[dict[str, str]],
        model: str | None = None,
        temperature: float = 0.0,
    ) -> str:
        """Backward-compatible: returns text only. Use ``complete_with_usage`` for metrics."""
        result = self.complete_with_usage(messages=messages, model=model, temperature=temperature)
        return result.text

    def complete_with_usage(
        self,
        *,
        messages: Sequence[dict[str, str]],
        model: str | None = None,
        temperature: float = 0.0,
    ) -> CompletionResult:
        """Returns text + token usage from a single completion call."""
        client = self._ensure_client()
        use_model = model or self._model
        resp = client.chat.completions.create(
            model=use_model,
            messages=list(messages),
            temperature=temperature,
        )
        usage = self._extract_usage(resp)
        self._last_usage = usage
        choice = resp.choices[0]
        content = choice.message.content
        return CompletionResult(text=(content or "").strip(), usage=usage)
