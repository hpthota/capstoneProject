"""WALLE — LLM-backed customer support agent (mandatory RAG + ReAct + wm_api; no BasicPyAgent dependency). Pipeline map: ``README.md`` in this package."""

from .prompts import default_strategy_id

__all__ = ["Agent", "AgentResult", "default_strategy_id"]


def __getattr__(name: str):
    if name in {"Agent", "AgentResult"}:
        from .agent import Agent, AgentResult

        return {"Agent": Agent, "AgentResult": AgentResult}[name]
    raise AttributeError(f"module 'walle' has no attribute {name!r}")
