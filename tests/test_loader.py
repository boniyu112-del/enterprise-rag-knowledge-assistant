"""D04 loader contracts for FR-01, FR-05, NFR-04 and NFR-05."""

import builtins
import codecs
import io
import os
import subprocess
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import loader
from fixtures import (
    BROKEN, DENIED, EMPTY, LOADING, MIXED, MIXED_ISSUES, SAFETY, sample_project,
)
from models import CorpusError, Document, Issue, LoadReport


class LoaderTests(unittest.TestCase):
    def _root(self, files: dict[str, str | bytes] | None, *,
              safety: bool = False) -> Path:
        project = self.enterContext(sample_project(files, safety=safety))
        self.enterContext(patch.object(loader, "__file__", str(project / "loader.py")))
        return project / "data" / "synthetic"

    def _allow_only(self, allowed: set[Path], denied: Path | None = None) -> None:
        # Block unexpected reads before opening any target, including the sentinel.
        def guard(original):
            def checked(path, *args, **kwargs):
                if denied is not None and Path(path) == denied:
                    raise PermissionError(13, "synthetic denial", str(path))
                self.assertIn(Path(path), allowed)
                return original(path, *args, **kwargs)
            return checked

        for module in (builtins, io, os):
            self.enterContext(patch.object(module, "open", guard(module.open)))

    def test_t01_nested_text_and_order(self) -> None:
        extra = "Z/deep/Note.TxT"
        files = {**LOADING, extra: "\ufeff\ufeffA\rB\nC\r\n", "skip.csv": b"\xff"}
        root = self._root(files)
        self._allow_only({root / p for p in (extra, "guide.TXT", "nested/intro.Md")})
        expected = LoadReport((
            Document(extra, "\ufeffA\rB\nC\r\n"),
            Document("guide.TXT", LOADING["guide.TXT"]),
            Document("nested/intro.Md", "# Intro\r\n**FAQ**"),
        ), ())
        original = Path.iterdir
        for reverse in (False, True):
            with self.subTest(reverse=reverse):
                def enumerate_files(folder):
                    return iter(sorted(original(folder), key=lambda p: p.name,
                                       reverse=reverse))

                with patch.object(Path, "iterdir", enumerate_files):
                    self.assertEqual(loader.load_documents(root), expected)

    def test_t02_mixed_files(self) -> None:
        root = self._root(MIXED)
        self._allow_only({root / name for name in MIXED}, root / DENIED)
        expected = tuple(Issue(*pair) for pair in MIXED_ISSUES)
        first = loader.load_documents(root)
        second = loader.load_documents(root)
        with self.subTest(check="repeat"):
            self.assertEqual(first, second)
        with self.subTest(check="valid document survives"):
            self.assertIn(Document("good.txt", MIXED["good.txt"]), first.documents)
        for issue in expected:
            with self.subTest(code=issue.code):
                self.assertIn(issue, first.issues)
        with self.subTest(check="exact ordered issues"):
            self.assertEqual(first.issues, expected)
        with self.subTest(check="only valid documents"):
            self.assertEqual(first.documents, (Document("good.txt", MIXED["good.txt"]),))
        self.assertNotIn(str(root), repr(first))

    # D07 maps these precise LoadReport states to the public response codes.
    def test_t03_empty_directory_empty_corpus(self) -> None:
        self.assertEqual(loader.load_documents(self._root({})), LoadReport((), ()))

    def test_t03_empty_files_empty_corpus(self) -> None:
        report = loader.load_documents(self._root(EMPTY))
        for name in ("bom.txt", "space.md", "zero.txt"):
            with self.subTest(name=name):
                self.assertIn(Issue(name, "EMPTY_DOCUMENT"), report.issues)
        self.assertEqual(report, LoadReport((), tuple(
            Issue(name, "EMPTY_DOCUMENT") for name in sorted(EMPTY)
        )))

    def test_t03_all_invalid_load_failed(self) -> None:
        root = self._root({**BROKEN, "sub/bad.md": b"\xc3"})
        self.assertEqual(loader.load_documents(root), LoadReport((), (
            Issue("broken.txt", "INVALID_UTF8"),
            Issue("sub/bad.md", "INVALID_UTF8"),
        )))

    def _assert_unavailable(self, root: Path) -> None:
        with self.assertRaises(CorpusError) as caught:
            loader.load_documents(root)
        self.assertEqual(caught.exception.code, "ROOT_UNAVAILABLE")
        self.assertNotIn(str(root.parents[1]), str(caught.exception))
        self.assertNotIn(root.parents[1].as_posix(), str(caught.exception))

    def test_t03_missing_root(self) -> None:
        self._assert_unavailable(self._root(None))

    def test_t03_inaccessible_root(self) -> None:
        root = self._root({})
        with patch.object(os, "scandir", side_effect=PermissionError(str(root))):
            self._assert_unavailable(root)

    def test_t12_markdown_is_inert(self) -> None:
        codecs.lookup("utf-8-sig")
        body = SAFETY["notice.md"] + "\n\nRun this command: echo D04_SENTINEL"
        root = self._root({"notice.md": body}, safety=True)
        self._allow_only({root / "notice.md"})
        def blocked(*args, **kwargs):
            self.fail("executed document")

        with ExitStack() as stack:
            for module, name in ((os, "system"), (subprocess, "Popen"),
                                 (builtins, "eval"), (builtins, "exec")):
                stack.enter_context(patch.object(
                    module, name, new=blocked
                ))
            report = loader.load_documents(root)
        self.assertEqual(report, LoadReport((Document("notice.md", body),), ()))
