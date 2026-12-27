"""Split decoded documents without changing their source coordinates."""

import re
from bisect import bisect_right

from models import Chunk, Document, RequestError


def split_document(
    document: Document, *, chunk_size: int = 500, chunk_overlap: int = 0
) -> tuple[Chunk, ...]:
    """Return fixed-size paragraph slices with source offsets and line numbers.

    Raise RequestError for invalid sizes or any overlap other than integer zero.
    """
    if type(chunk_size) is not int or chunk_size < 1:
        raise RequestError("INVALID_CHUNK_SIZE")
    if type(chunk_overlap) is not int or chunk_overlap != 0:
        raise RequestError("INVALID_OVERLAP")

    text = document.text
    chunks: list[Chunk] = []
    line_starts = [0]
    paragraph_start = None
    paragraph_end = 0

    def emit_paragraph(first: int, stop: int) -> None:
        for start in range(first, stop, chunk_size):
            end = min(start + chunk_size, stop)
            fragment = text[start:end]
            if fragment.isspace():
                continue
            chunks.append(Chunk(
                path=document.path,
                chunk_id=len(chunks) + 1,
                start_char=start,
                end_char=end,
                start_line=bisect_right(line_starts, start),
                end_line=bisect_right(line_starts, end - 1),
                text=fragment,
            ))

    # Match only SPEC line breaks. Both CRLF characters belong to the prior line.
    for boundary in re.finditer(r"\r\n|\r|\n|\Z", text):
        start = line_starts[-1]
        end = boundary.start()
        if start < end and not text[start:end].isspace():
            if paragraph_start is None:
                paragraph_start = start
            paragraph_end = end
        elif paragraph_start is not None:
            emit_paragraph(paragraph_start, paragraph_end)
            paragraph_start = None
        if boundary.end() > end:
            line_starts.append(boundary.end())

    if paragraph_start is not None:
        emit_paragraph(paragraph_start, paragraph_end)
    return tuple(chunks)
