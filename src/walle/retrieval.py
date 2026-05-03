"""Chroma-backed mandatory policy retrieval. Pipeline map: ``README.md`` in this package."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol, runtime_checkable

from langchain_core.documents import Document

# Chunking defaults (documented in phase4_findings.md)
CHUNK_SIZE = 900
CHUNK_OVERLAP = 150
DEFAULT_K = 4
DEFAULT_SCORE_THRESHOLD = 0.22
WALLE_COLLECTION = "walle_policy"
# Policy corpus: all text/markdown under repo `Policy Documents/`
_POLICY_GLOBS = ("*.txt", "*.md")


def _chroma_settings(persist_directory: str | Path) -> object:
    """Use no-op product telemetry and disable anonymized telemetry (no PostHog / network)."""
    import chromadb

    p = str(persist_directory)
    return chromadb.config.Settings(
        persist_directory=p,
        is_persistent=True,
        anonymized_telemetry=False,
        chroma_product_telemetry_impl="walle.chroma_noop_telemetry.NoOpProductTelemetry",
    )


def repo_root() -> Path:
    """Repository root (parent of `src/`)."""
    return Path(__file__).resolve().parents[2]


def policy_documents_dir() -> Path:
    return repo_root() / "Policy Documents"


def default_chroma_directory() -> Path:
    """Persisted Chroma DB (gitignored)."""
    return Path(__file__).resolve().parent / "chroma_store"


def _list_policy_files() -> list[Path]:
    base = policy_documents_dir()
    if not base.is_dir():
        return []
    paths: list[Path] = []
    for pattern in _POLICY_GLOBS:
        paths.extend(sorted(base.glob(pattern)))
    # De-duplicate while preserving order
    seen: set[str] = set()
    out: list[Path] = []
    for p in paths:
        key = str(p.resolve())
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def _load_policy_documents() -> list[Document]:
    docs: list[Document] = []
    for path in _list_policy_files():
        text = path.read_text(encoding="utf-8", errors="replace")
        docs.append(
            Document(
                page_content=text.strip() or "(empty file)",
                metadata={"source": path.name},
            )
        )
    return docs


def _chroma_dir_ready(path: Path) -> bool:
    if not path.is_dir():
        return False
    try:
        return any(path.iterdir())
    except OSError:
        return False


def build_policy_index(
    *,
    chroma_dir: Path | None = None,
    collection_name: str = WALLE_COLLECTION,
    reset: bool = True,
) -> int:
    """
    Chunk policy files, embed with OpenAI, persist Chroma.
    Returns number of chunks indexed.
    """
    import time

    from langchain_chroma import Chroma
    from langchain_openai import OpenAIEmbeddings
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    from openai import APIConnectionError, APITimeoutError

    chroma_path = chroma_dir or default_chroma_directory()
    raw_docs = _load_policy_documents()
    if not raw_docs:
        raise FileNotFoundError(f"No policy files found under {policy_documents_dir()}")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        length_function=len,
    )
    splits = splitter.split_documents(raw_docs)
    if not splits:
        raise RuntimeError("Chunking produced no segments.")

    if reset and chroma_path.exists():
        shutil.rmtree(chroma_path)
    chroma_path.mkdir(parents=True, exist_ok=True)

    ef = OpenAIEmbeddings(
        model=os.environ.get("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"),
    )
    pd = str(chroma_path)
    max_embed_attempts = 3
    for attempt in range(max_embed_attempts):
        if attempt > 0:
            if chroma_path.exists():
                shutil.rmtree(chroma_path)
            chroma_path.mkdir(parents=True, exist_ok=True)
        try:
            Chroma.from_documents(
                documents=splits,
                embedding=ef,
                persist_directory=pd,
                collection_name=collection_name,
                client_settings=_chroma_settings(pd),
            )
            break
        except (APIConnectionError, APITimeoutError):
            if attempt + 1 >= max_embed_attempts:
                raise
            time.sleep(1.0 * (2**attempt))
    return len(splits)


RetrievalStatus = Literal[
    "ok",
    "no_relevant_policy",
    "disabled",
    "index_missing",
    "error",
]


@dataclass(frozen=True)
class RetrievalBundle:
    """Result of one retrieval pass for injection into the LLM."""

    context_block: str
    sources: tuple[str, ...]
    top_score: float | None
    status: RetrievalStatus
    error_detail: str | None = None


@runtime_checkable
class PolicyRetriever(Protocol):
    def retrieve(
        self,
        query: str,
        *,
        k: int = DEFAULT_K,
        score_threshold: float | None = DEFAULT_SCORE_THRESHOLD,
    ) -> RetrievalBundle: ...


class LangChainPolicyRetriever:
    """OpenAI embeddings + persisted Chroma (built via `build_policy_index`)."""

    def __init__(
        self,
        *,
        chroma_dir: Path | None = None,
        collection_name: str = WALLE_COLLECTION,
        embedding_model: str | None = None,
    ) -> None:
        self._chroma_dir = chroma_dir or default_chroma_directory()
        self._collection_name = collection_name
        self._embedding_model = embedding_model or os.environ.get(
            "OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"
        )
        self._cached_store_path: str | None = None
        self._embeddings: Any | None = None
        self._store: Any | None = None

    def _get_chroma_store(self) -> tuple[Any | None, str | None]:
        """Reuse one Chroma client per resolved persist directory (warm path)."""
        from langchain_chroma import Chroma
        from langchain_openai import OpenAIEmbeddings

        if not _chroma_dir_ready(self._chroma_dir):
            return None, None
        pd = str(self._chroma_dir.resolve())
        if self._store is not None and self._cached_store_path == pd and self._embeddings is not None:
            return self._store, None
        try:
            self._embeddings = OpenAIEmbeddings(model=self._embedding_model)
            self._store = Chroma(
                persist_directory=pd,
                embedding_function=self._embeddings,
                collection_name=self._collection_name,
                create_collection_if_not_exists=False,
                client_settings=_chroma_settings(pd),
            )
            self._cached_store_path = pd
            return self._store, None
        except Exception as exc:
            self._store = None
            self._embeddings = None
            self._cached_store_path = None
            return None, str(exc)

    def retrieve(
        self,
        query: str,
        *,
        k: int = DEFAULT_K,
        score_threshold: float | None = DEFAULT_SCORE_THRESHOLD,
    ) -> RetrievalBundle:
        if not _chroma_dir_ready(self._chroma_dir):
            return RetrievalBundle(
                context_block=_index_missing_block(),
                sources=(),
                top_score=None,
                status="index_missing",
            )
        store, init_err = self._get_chroma_store()
        if store is None:
            msg = init_err or "Could not open Chroma policy index."
            return RetrievalBundle(
                context_block=_error_block(msg),
                sources=(),
                top_score=None,
                status="error",
                error_detail=msg,
            )

        try:
            ranked = store.similarity_search_with_relevance_scores(
                query, k=k, score_threshold=None
            )
        except Exception as exc:
            return RetrievalBundle(
                context_block=_error_block(str(exc)),
                sources=(),
                top_score=None,
                status="error",
                error_detail=str(exc),
            )

        if not ranked:
            return RetrievalBundle(
                context_block=_no_relevant_block(None),
                sources=(),
                top_score=None,
                status="no_relevant_policy",
            )

        top_score = float(ranked[0][1])
        thr = score_threshold if score_threshold is not None else 0.0
        kept = [(d, float(s)) for d, s in ranked if s >= thr]
        if not kept:
            return RetrievalBundle(
                context_block=_no_relevant_block(top_score),
                sources=(),
                top_score=top_score,
                status="no_relevant_policy",
            )

        parts: list[str] = [
            "## Retrieved policy snippets",
            "Use ONLY the following for specific policy facts (windows, amounts, exceptions). "
            "Cite the Source filename when you rely on a snippet. Do not contradict these snippets.",
            "",
        ]
        sources: list[str] = []
        for doc, score in kept:
            src = str(doc.metadata.get("source", "unknown"))
            sources.append(src)
            parts.append(f"### Source: {src} (relevance {score:.3f})")
            parts.append(doc.page_content.strip())
            parts.append("")

        parts.append("## Retrieval status: OK")
        return RetrievalBundle(
            context_block="\n".join(parts).strip(),
            sources=tuple(dict.fromkeys(sources)),
            top_score=top_score,
            status="ok",
        )


def disabled_retrieval_bundle() -> RetrievalBundle:
    """Explicit RETRIEVAL_DISABLED block for evidence scripts (e.g. compare_retrieval A/B). Runtime chat always retrieves."""
    return RetrievalBundle(
        context_block=(
            "## Retrieval status: RETRIEVAL_DISABLED\n"
            "No policy snippets were retrieved for this turn. "
            "Do not invent specific return windows, refund timelines, or fee amounts from memory. "
            "Give high-level guidance and direct the customer to official Walmart help or their order details."
        ),
        sources=(),
        top_score=None,
        status="disabled",
    )


def _index_missing_block() -> str:
    return (
        "## Retrieval status: INDEX_MISSING\n"
        "The policy knowledge index is not built or not found on disk. "
        "Do not invent specific policy windows or dollar thresholds. "
        "Tell the customer you cannot access the policy library right now and suggest official help or a human agent."
    )


def _error_block(msg: str) -> str:
    return (
        "## Retrieval status: RETRIEVAL_ERROR\n"
        f"Technical detail (do not repeat verbatim to customer): {msg}\n"
        "Apologize briefly, avoid fabricating policy, and suggest retrying later or contacting support."
    )


def _no_relevant_block(top: float | None) -> str:
    hint = f" Best match relevance was {top:.3f} (below threshold)." if top is not None else ""
    return (
        "## Retrieval status: NO_RELEVANT_POLICY\n"
        f"No on-file policy snippet met the relevance threshold.{hint} "
        "State that you cannot confirm the exact policy from the knowledge base for this question. "
        "Offer escalation or official channels; do not guess numbers or dates."
    )


def build_index_main(argv: list[str] | None = None) -> int:
    """CLI entry for `python -m walle index-build`."""
    from .local_secrets import bootstrap_openai_env_from_streamlit_secrets

    bootstrap_openai_env_from_streamlit_secrets()
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        print("OPENAI_API_KEY is required to embed policies.", flush=True)
        return 1
    try:
        n = build_policy_index()
    except Exception as exc:
        print(f"Index build failed: {type(exc).__name__}: {exc}", flush=True)
        return 1
    print(f"Indexed {n} chunks into {default_chroma_directory()}", flush=True)
    return 0
