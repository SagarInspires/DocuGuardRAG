import re
import threading

from rank_bm25 import BM25Okapi

from app.core.vector_store import (
    get_all_chunks_from_vector_store,
    get_vector_store_count,
)

# One BM25 index per source (None -> all documents), built lazily and cached.
# Each entry is (collection_count_at_build, BM25Okapi, chunks). Entries are
# immutable once stored, so concurrent searches never see a half-built index.
_ALL_SOURCES_KEY = "__all__"
_cache: dict[str, tuple[int, BM25Okapi, list[dict]]] = {}
_lock = threading.Lock()


def tokenize(text: str) -> list[str]:
    text = text.lower()
    return re.findall(r"\b\w+\b", text)


def _cache_key(source: str | None) -> str:
    return _ALL_SOURCES_KEY if source is None else f"source:{source}"


def invalidate_bm25_cache(source: str | None = None) -> None:
    """
    Call after chunks are added or removed. Adding/removing one document
    changes the "all sources" corpus too, so that entry is always dropped.
    """
    with _lock:
        if source is None:
            _cache.clear()
        else:
            _cache.pop(_cache_key(source), None)
            _cache.pop(_ALL_SOURCES_KEY, None)


def build_bm25_index(chunks: list[dict]) -> int:
    """
    Kept for callers that index documents (API upload, eval script).
    The index is now built lazily per source from the vector store, so this
    only drops cached indexes that the new chunks have made stale.
    """
    invalidate_bm25_cache()
    return len(chunks)


def _get_index(source: str | None):
    key = _cache_key(source)
    current_count = get_vector_store_count()

    with _lock:
        cached = _cache.get(key)

        if cached is not None and cached[0] == current_count:
            return cached[1], cached[2]

        chunks = get_all_chunks_from_vector_store(source=source)

        if not chunks:
            _cache.pop(key, None)
            return None, []

        tokenized_corpus = [tokenize(chunk["text"]) for chunk in chunks]
        index = BM25Okapi(tokenized_corpus)

        _cache[key] = (current_count, index, chunks)

        return index, chunks


def search_bm25(
    query: str,
    top_k: int = 5,
    source: str | None = None
) -> list[dict]:
    index, chunks = _get_index(source)

    if index is None:
        return []

    tokenized_query = tokenize(query)

    if not tokenized_query:
        return []

    scores = index.get_scores(tokenized_query)

    ranked_indices = sorted(
        range(len(scores)),
        key=lambda i: scores[i],
        reverse=True
    )

    results = []

    for i in ranked_indices[:top_k]:
        chunk = chunks[i].copy()
        chunk["bm25_score"] = float(scores[i])
        results.append(chunk)

    return results
