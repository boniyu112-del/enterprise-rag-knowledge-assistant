"""Immutable request values and structured input errors."""

from dataclasses import dataclass


class RequestError(ValueError):
    """The public code follows SPEC section 6."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class SearchRequest:
    """Validate in SPEC order, preserving the original Unicode query."""

    query: str
    top_k: int = 3
    chunk_size: int = 500
    chunk_overlap: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.query, str):
            raise RequestError("INVALID_QUERY")
        try:
            self.query.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise RequestError("INVALID_QUERY") from exc
        if not self.query.strip():
            raise RequestError("EMPTY_QUERY")

        # Exact integer types exclude bool, including False as overlap.
        if type(self.top_k) is not int or self.top_k < 1:
            raise RequestError("INVALID_TOP_K")
        if type(self.chunk_size) is not int or self.chunk_size < 1:
            raise RequestError("INVALID_CHUNK_SIZE")
        if type(self.chunk_overlap) is not int or self.chunk_overlap != 0:
            raise RequestError("INVALID_OVERLAP")


class CorpusError(Exception):
    """Root failure with a public code and no filesystem details."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Document:
    path: str
    text: str


@dataclass(frozen=True)
class Issue:
    path: str
    code: str


@dataclass(frozen=True)
class LoadReport:
    documents: tuple[Document, ...]
    issues: tuple[Issue, ...]


@dataclass(frozen=True)
class Chunk:
    """Original text with half-open character offsets and inclusive lines."""

    path: str
    chunk_id: int
    start_char: int
    end_char: int
    start_line: int
    end_line: int
    text: str


@dataclass(frozen=True)
class Hit:
    """Positive keyword score and the original source chunk."""

    score: int
    source: Chunk


@dataclass(frozen=True)
class SearchResponse:
    """Unified outcome with ranked sources and relative loader diagnostics."""

    status: str
    code: str
    message: str
    results: tuple[Hit, ...]
    issues: tuple[Issue, ...]
