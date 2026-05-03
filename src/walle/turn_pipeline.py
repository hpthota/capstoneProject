"""Shared turn-building helpers (retrieval); keeps Agent slimmer. Pipeline map: ``README.md`` in this package."""

from __future__ import annotations

from .retrieval import LangChainPolicyRetriever, PolicyRetriever, RetrievalBundle


def run_policy_retrieval(
    user_text: str,
    *,
    retriever: PolicyRetriever | None,
    k: int,
    score_threshold: float | None,
) -> RetrievalBundle:
    """Always run policy RAG (mandatory path); inject ``retriever`` in tests."""
    if retriever is not None:
        return retriever.retrieve(user_text, k=k, score_threshold=score_threshold)
    return LangChainPolicyRetriever().retrieve(user_text, k=k, score_threshold=score_threshold)
