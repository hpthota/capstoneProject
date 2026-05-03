# Phase 4 — retrieval findings

## Chunking and index

| Parameter | Value |
|-----------|-------|
| Splitter | `RecursiveCharacterTextSplitter` |
| `chunk_size` | 900 characters |
| `chunk_overlap` | 150 characters |
| Embeddings | `text-embedding-3-small` (override with `OPENAI_EMBEDDING_MODEL`) |
| Vector store | Chroma persisted under `src/walle/chroma_store/` |
| Collection name | `walle_policy` |

Corpus: all `*.txt` and `*.md` files under repository `Policy Documents/`.

## Relevance threshold

Default minimum score for a chunk to be injected: **0.22** on the 0–1 relevance scale from `similarity_search_with_relevance_scores`. If all top-`k` matches fall below this, the model receives `## Retrieval status: NO_RELEVANT_POLICY` and must not invent policy specifics.

## Chroma telemetry

Chroma is configured with a no-op product telemetry implementation ([`walle/chroma_noop_telemetry.py`](walle/chroma_noop_telemetry.py)) so the default PostHog path is not used. That avoids `Failed to send telemetry event ... capture() takes 1 positional argument` noise when `posthog>=6` is installed (API mismatch with older Chroma callers).

## Failure modes to watch

1. **Index missing** — first-time clone: run `PYTHONPATH=src python -m walle index-build`; UI shows `INDEX_MISSING` until then.
2. **Threshold too high** — legitimate chunks dropped → overly cautious answers; lower the sidebar threshold slightly.
3. **Threshold too low** — weakly related chunks may add noise; raise threshold or reduce `k`.
4. **Embedding / API errors** — `RETRIEVAL_ERROR` path; chat may still run if the LLM is reachable but retrieval failed.

## With vs without retrieval

See generated evidence table: [phase4_retrieval_comparison.md](phase4_retrieval_comparison.md) (run `PYTHONPATH=src python src/walle/scripts/compare_retrieval.py` with a valid API key and built index).
