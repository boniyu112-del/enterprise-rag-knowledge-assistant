"""Coordinate validated requests against the trusted local corpus."""

from dataclasses import replace
from pathlib import Path

import loader
from chunking import split_document
from models import (
    CorpusError, RequestError, SearchRequest, SearchResponse,
)
from retrieval import parse_keywords, rank_chunks


_MESSAGES = {
    "INVALID_JSON": "请输入有效的 JSON。",
    "INVALID_REQUEST": "请求结构无效。",
    "INVALID_QUERY": "查询必须是有效的 Unicode 字符串。",
    "EMPTY_QUERY": "请输入查询关键词。",
    "INVALID_TOP_K": "top_k 必须为正整数。",
    "INVALID_CHUNK_SIZE": "chunk_size 必须为正整数。",
    "INVALID_OVERLAP": "chunk_overlap 必须为整数 0。",
    "UNSAFE_ROOT": "知识库路径不安全。",
    "ROOT_UNAVAILABLE": "知识库目录不可用。",
    "EMPTY_CORPUS": "知识库中没有可用文档。",
    "LOAD_FAILED": "知识库加载失败。",
}


def _invalid_request(code: str) -> SearchResponse:
    """Map a validated request error code without exposing input or paths."""
    return SearchResponse("invalid_request", code, _MESSAGES[code], (), ())


def search(request: SearchRequest, *, root: Path) -> SearchResponse:
    """Search a trusted root, retaining relative diagnostics and original chunks."""
    if not isinstance(request, SearchRequest):
        return _invalid_request("INVALID_REQUEST")
    try:
        # Reconstruct the frozen value to run its validation before any I/O.
        request = replace(request)
    except RequestError as exc:
        return _invalid_request(exc.code)

    try:
        report = loader.load_documents(root)
    except CorpusError as exc:
        return SearchResponse("load_error", exc.code, _MESSAGES[exc.code], (), ())

    if not report.documents:
        failed = any(issue.code != "EMPTY_DOCUMENT" for issue in report.issues)
        code = "LOAD_FAILED" if failed else "EMPTY_CORPUS"
        return SearchResponse("load_error", code, _MESSAGES[code], (), report.issues)

    chunks = (
        chunk
        for document in report.documents
        for chunk in split_document(
            document,
            chunk_size=request.chunk_size,
            chunk_overlap=request.chunk_overlap,
        )
    )
    hits = rank_chunks(chunks, parse_keywords(request.query), top_k=request.top_k)
    if not hits:
        return SearchResponse(
            "no_match", "NO_MATCH", "证据不足，未找到相关资料。", (), report.issues
        )
    return SearchResponse("ok", "OK", "", hits, report.issues)
