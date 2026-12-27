"""Offline, literal keyword retrieval over original source chunks."""

from collections.abc import Iterable

from models import Chunk, Hit, RequestError


def parse_keywords(query: str) -> tuple[str, ...]:
    """Split Unicode whitespace and preserve first occurrence after case folding."""
    if not isinstance(query, str):
        raise RequestError("INVALID_QUERY")
    try:
        query.encode("utf-8")
    except UnicodeEncodeError:
        raise RequestError("INVALID_QUERY") from None
    words = tuple(dict.fromkeys(word.casefold() for word in query.split()))
    if not words:
        raise RequestError("EMPTY_QUERY")
    return words


def _terms(keywords: tuple[str, ...]) -> set[str]:
    terms = {word.casefold() for word in keywords if word.strip()}
    if not terms:
        raise RequestError("EMPTY_QUERY")
    return terms


def _score(chunk: Chunk, terms: set[str]) -> int:
    body = chunk.text.casefold()
    return sum(term in body for term in terms)


def score_chunk(chunk: Chunk, keywords: tuple[str, ...]) -> int:
    """Count distinct literal matches in one chunk. Reject empty keywords."""
    return _score(chunk, _terms(keywords))


def rank_chunks(
    chunks: Iterable[Chunk], keywords: tuple[str, ...], *, top_k: int = 3
) -> tuple[Hit, ...]:
    """Keep original sources for positive hits. Require keywords and positive K."""
    terms = _terms(keywords)
    if type(top_k) is not int or top_k < 1:
        raise RequestError("INVALID_TOP_K")

    hits = []
    for chunk in chunks:
        score = _score(chunk, terms)
        if score:
            hits.append(Hit(score, chunk))
    hits.sort(key=lambda hit: (-hit.score, hit.source.path, hit.source.chunk_id))
    return tuple(hits[:top_k])
