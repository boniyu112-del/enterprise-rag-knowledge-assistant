"""T12 access checks for a controlled, static local corpus."""

import os
import stat
from pathlib import Path

from models import CorpusError, Document, Issue, LoadReport


def _is_link(info: os.stat_result) -> bool:
    attributes = getattr(info, "st_file_attributes", 0)
    return stat.S_ISLNK(info.st_mode) or bool(
        attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _trusted_root(root: Path) -> Path:
    expected = Path(__file__).parent / "data" / "synthetic"
    # Reject device/UNC names and lexical escapes before any filesystem probe.
    if (
        not root.is_absolute()
        or root.drive.startswith("\\\\")
        or ".." in root.parts
        or root != expected
    ):
        raise CorpusError("UNSAFE_ROOT")

    try:
        # Walk from the volume down. Never resolve through a rejected ancestor.
        for part in (*reversed(expected.parents), expected):
            info = part.lstat()
            if _is_link(info):
                raise CorpusError("UNSAFE_ROOT")
            if not stat.S_ISDIR(info.st_mode):
                raise CorpusError("ROOT_UNAVAILABLE")
        if expected.resolve(strict=True) != expected:
            raise CorpusError("UNSAFE_ROOT")
    except OSError:
        raise CorpusError("ROOT_UNAVAILABLE") from None
    return expected


def _single_file(info: os.stat_result) -> bool:
    return (
        stat.S_ISREG(info.st_mode)
        and not _is_link(info)
        and info.st_nlink == 1
    )


def load_documents(root: Path) -> LoadReport:
    """Return permitted documents and relative issues, or raise CorpusError."""
    base = _trusted_root(root)
    pending = [base]
    documents: list[Document] = []
    issues: list[Issue] = []

    while pending:
        directory = pending.pop()
        try:
            children = list(directory.iterdir())
        except OSError:
            if directory == base:
                raise CorpusError("ROOT_UNAVAILABLE") from None
            issues.append(Issue(directory.relative_to(base).as_posix(), "READ_ERROR"))
            continue

        for path in children:
            name = path.relative_to(base).as_posix()
            try:
                info = path.lstat()
                if _is_link(info) or not path.resolve(strict=True).is_relative_to(base):
                    issues.append(Issue(name, "UNSAFE_PATH"))
                    continue
                if stat.S_ISDIR(info.st_mode):
                    pending.append(path)
                    continue
                if not _single_file(info):
                    issues.append(Issue(name, "UNSAFE_PATH"))
                    continue
                if path.suffix.lower() not in {".txt", ".md"}:
                    continue
                if not _single_file(path.lstat()):
                    issues.append(Issue(name, "UNSAFE_PATH"))
                    continue
            except OSError:
                issues.append(Issue(name, "UNSAFE_PATH"))
                continue

            # Only the approved file is opened. Markdown is inert text.
            try:
                text = path.read_bytes().decode("utf-8-sig")
            except OSError:
                issues.append(Issue(name, "READ_ERROR"))
            except UnicodeDecodeError:
                issues.append(Issue(name, "INVALID_UTF8"))
            else:
                if not text or text.isspace():
                    issues.append(Issue(name, "EMPTY_DOCUMENT"))
                    continue
                documents.append(Document(name, text))

    return LoadReport(
        tuple(sorted(documents, key=lambda doc: doc.path)),
        tuple(sorted(issues, key=lambda issue: (issue.path, issue.code))),
    )
