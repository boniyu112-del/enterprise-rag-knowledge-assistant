"""Local JSON request parsing for the offline search baseline."""

import json
import math
from dataclasses import asdict
from pathlib import Path

import service
from models import RequestError, SearchRequest


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise RequestError("INVALID_JSON")
    return obj


def _finite_float(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise RequestError("INVALID_JSON")
    return value


def parse_request(payload: str) -> SearchRequest:
    """Parse one JSON object or raise RequestError with the first SPEC code."""
    if not isinstance(payload, str):
        raise RequestError("INVALID_JSON")
    try:
        obj = json.loads(
            payload,
            object_pairs_hook=_unique_object,
            parse_constant=_finite_float,
            parse_float=_finite_float,
        )
    except RequestError:
        raise
    except (ValueError, RecursionError) as exc:
        # Includes the decoder's integer digit and nesting limits.
        raise RequestError("INVALID_JSON") from exc

    fields = {"query", "top_k", "chunk_size", "chunk_overlap"}
    if not isinstance(obj, dict) or obj.keys() - fields:
        raise RequestError("INVALID_REQUEST")
    if "query" not in obj:
        raise RequestError("INVALID_QUERY")
    return SearchRequest(**obj)


def search_json(payload: str, *, root: Path) -> str:
    """Return a Unicode JSON response for one request and a caller-supplied root."""
    try:
        request = parse_request(payload)
    except RequestError as exc:
        response = service._invalid_request(exc.code)
    else:
        response = service.search(request, root=root)
    return json.dumps(asdict(response), ensure_ascii=False, allow_nan=False)
