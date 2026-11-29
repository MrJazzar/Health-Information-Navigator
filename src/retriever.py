"""Cosine-similarity retrieval and validated local index persistence."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

from src.embeddings import EmbeddingProvider, normalize_rows

INDEX_VERSION = 1
_TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
_STOP_WORDS = frozenset(
    "a an and are as at be been by can do does for from had has have how i in "
    "is it its me my of on or our the their them these they this to was were what "
    "when where which who with you your".split()
)
_LEXICAL_RERANK_WEIGHT = 0.1


class RetrievalError(RuntimeError):
    """Raised for unavailable, malformed, or incompatible retrieval indexes."""


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def save_index(
    index_path: Path,
    chunks: list[dict[str, Any]],
    embeddings: np.ndarray,
    source_sha256: str,
    embedding_id: str,
    chunking_config: dict[str, int] | None = None,
) -> None:
    if len(chunks) != embeddings.shape[0]:
        raise RetrievalError("Chunk and embedding counts do not match.")
    if embeddings.ndim != 2 or not np.isfinite(embeddings).all():
        raise RetrievalError("Embedding matrix is malformed.")
    index_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": INDEX_VERSION,
        "source_sha256": source_sha256,
        "embedding_id": embedding_id,
        "chunking_config": chunking_config or {},
        "chunks": chunks,
        "embeddings": normalize_rows(embeddings).tolist(),
    }
    temporary = index_path.with_suffix(index_path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    temporary.replace(index_path)


def load_index(
    index_path: Path,
    provider: EmbeddingProvider,
    expected_source_sha256: str | None = None,
    expected_chunking_config: dict[str, int] | None = None,
) -> tuple[list[dict[str, Any]], np.ndarray]:
    if not index_path.is_file():
        raise RetrievalError(
            f"Retrieval index is missing: {index_path}. Run scripts/build_index.py."
        )
    try:
        payload = json.loads(index_path.read_text(encoding="utf-8"))
        chunks = payload["chunks"]
        embeddings = np.asarray(payload["embeddings"], dtype=np.float32)
        if payload["version"] != INDEX_VERSION:
            raise RetrievalError("Stored index version is unsupported; rebuild the index.")
        if payload["embedding_id"] != provider.identifier:
            raise RetrievalError("Embedding configuration changed; rebuild the index.")
        if expected_source_sha256 and payload["source_sha256"] != expected_source_sha256:
            raise RetrievalError("Source PDF changed; rebuild the index.")
        if (
            expected_chunking_config is not None
            and payload.get("chunking_config") != expected_chunking_config
        ):
            raise RetrievalError("Chunking configuration changed; rebuild the index.")
        if not isinstance(chunks, list) or not chunks:
            raise RetrievalError("Stored index contains no chunks; rebuild the index.")
        if embeddings.ndim != 2 or embeddings.shape[0] != len(chunks):
            raise RetrievalError("Stored index vectors do not match the chunks.")
        if not np.isfinite(embeddings).all():
            raise RetrievalError("Stored index contains invalid vector values.")
        for chunk in chunks:
            if not all(
                key in chunk
                for key in ("chunk_id", "source_filename", "page_start", "page_end", "text")
            ):
                raise RetrievalError("Stored index has malformed chunk metadata.")
        return chunks, normalize_rows(embeddings)
    except RetrievalError:
        raise
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise RetrievalError(f"Could not read stored index: {exc}") from exc


def retrieve(
    query: str,
    chunks: list[dict[str, Any]],
    embeddings: np.ndarray,
    provider: EmbeddingProvider,
    top_k: int = 3,
    min_similarity: float = 0.08,
) -> list[dict[str, Any]]:
    if not query.strip():
        return []
    if top_k < 1:
        raise ValueError("top_k must be positive.")
    if not 0 <= min_similarity <= 1:
        raise ValueError("min_similarity must be between 0 and 1.")
    ranked = rank_chunks(query, chunks, embeddings, provider, top_k)
    return [
        result
        for result in ranked
        if float(result["similarity"]) >= min_similarity
    ]


def _lexical_scores(query: str, chunks: list[dict[str, Any]]) -> np.ndarray:
    query_terms = {
        token
        for token in _TOKEN_PATTERN.findall(query.casefold())
        if len(token) > 2 and token not in _STOP_WORDS
    }
    if not query_terms:
        return np.zeros(len(chunks), dtype=np.float32)

    documents = [
        [
            token
            for token in _TOKEN_PATTERN.findall(chunk["text"].casefold())
            if len(token) > 2 and token not in _STOP_WORDS
        ]
        for chunk in chunks
    ]
    document_frequencies = Counter(
        term for document in documents for term in set(document)
    )
    document_count = len(documents)
    average_length = sum(map(len, documents)) / document_count or 1.0
    scores = np.zeros(document_count, dtype=np.float32)

    for index, document in enumerate(documents):
        frequencies = Counter(document)
        for term in query_terms:
            frequency = frequencies[term]
            if not frequency:
                continue
            inverse_frequency = math.log(
                1
                + (document_count - document_frequencies[term] + 0.5)
                / (document_frequencies[term] + 0.5)
            )
            length_normalizer = 1.2 * (
                0.25 + 0.75 * len(document) / average_length
            )
            scores[index] += (
                inverse_frequency
                * frequency
                * 2.2
                / (frequency + length_normalizer)
            )
    return scores


def rank_chunks(
    query: str,
    chunks: list[dict[str, Any]],
    embeddings: np.ndarray,
    provider: EmbeddingProvider,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Return the unthresholded top-k rankings for evaluation and diagnostics."""
    if not query.strip():
        return []
    if top_k < 1:
        raise ValueError("top_k must be positive.")
    if not chunks or embeddings.ndim != 2 or embeddings.shape[0] != len(chunks):
        raise RetrievalError("Chunks and stored embeddings are inconsistent.")
    query_vector = provider.embed_query(query)
    if query_vector.shape[1] != embeddings.shape[1]:
        raise RetrievalError("Query and index embedding dimensions do not match.")
    similarities = normalize_rows(embeddings) @ normalize_rows(query_vector)[0]
    lexical_scores = _lexical_scores(query, chunks)
    max_lexical_score = float(lexical_scores.max())
    if max_lexical_score > 0:
        ranking_scores = (
            (1 - _LEXICAL_RERANK_WEIGHT) * similarities
            + _LEXICAL_RERANK_WEIGHT * lexical_scores / max_lexical_score
        )
    else:
        ranking_scores = similarities
    ranked = np.argsort(-ranking_scores)[:top_k]
    return [
        {**chunks[int(index)], "similarity": float(similarities[int(index)])}
        for index in ranked
    ]
