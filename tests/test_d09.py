"""D09 regression checks for direct keyword calls and benchmark provenance."""

import json
import unittest
from unittest.mock import patch

import loader
from models import Chunk, RequestError
from retrieval import rank_chunks, score_chunk

if __package__:
    from . import benchmark
    from .fixtures import sample_project
else:
    import benchmark
    from fixtures import sample_project


class KeywordTests(unittest.TestCase):
    chunk = Chunk("A.md", 1, 0, 7, 1, 1, "Rag RAG")

    def _reject(self, terms):
        for fn, arg in ((score_chunk, self.chunk), (rank_chunks, [self.chunk])):
            with self.subTest(function=fn.__name__):
                with self.assertRaises(RequestError) as caught:
                    fn(arg, terms)
                self.assertEqual(caught.exception.code, "EMPTY_QUERY")

    def test_empty_string(self):
        self._reject(("",))

    def test_whitespace_only(self):
        self._reject((" \t\u3000",))

    def test_mixed_terms(self):
        terms = ("", "RAG", " ", "rag")
        with self.subTest(function="score_chunk"):
            self.assertEqual(score_chunk(self.chunk, terms), 1)
        with self.subTest(function="rank_chunks"):
            self.assertEqual(rank_chunks([self.chunk], terms),
                             rank_chunks([self.chunk], ("rag",)))

    def test_valid_terms(self):
        terms = ("rag", "ag", "RAG")
        self.assertEqual(score_chunk(self.chunk, terms), 2)
        hits = rank_chunks([self.chunk], terms)
        self.assertEqual([(h.score, h.source) for h in hits], [(2, self.chunk)])


class SourceTests(unittest.TestCase):
    def _run(self, **changes):
        # Two identical paragraphs, each five code points including CRLF.
        text = "A\r\n\U0001f310B"
        project = self.enterContext(sample_project({"A.md": text + "\r\n\r\n" + text}))
        root = project / "data" / "synthetic"
        self.enterContext(patch.object(loader, "__file__", str(project / "loader.py")))
        source = dict(path="A.md", chunk_id=2, start_char=9, end_char=14,
                      start_line=4, end_line=5, text=text)
        source.update(changes)
        timed = False
        calls = 0

        def clock():
            nonlocal timed
            timed = not timed
            return int(not timed)

        def search(payload, *, root):
            nonlocal calls
            calls += 1
            return json.dumps(dict(status="ok", code="OK", message="", issues=[],
                                   results=[dict(score=1, source=source)]))

        original = loader.load_documents

        def read(path):
            self.assertFalse(timed)
            return original(path)

        with patch.object(loader, "load_documents", read):
            row = benchmark._measure(root, "B", (("A.md", 2, 1),), search, clock)
        self.assertEqual(calls, 6)
        self.assertTrue(row["stable"])
        self.assertEqual(row["counts"], [(1, 1)] * 5)
        return row["matches"]

    def test_correct_source(self):
        self.assertTrue(self._run())

    def test_wrong_text(self):
        self.assertFalse(self._run(text="X\r\n\U0001f310B"))

    def test_wrong_start_offset(self):
        self.assertFalse(self._run(start_char=8))

    def test_wrong_end_offset(self):
        self.assertFalse(self._run(end_char=15))

    def test_wrong_start_line(self):
        self.assertFalse(self._run(start_line=3))

    def test_wrong_end_line(self):
        self.assertFalse(self._run(end_line=6))

    def test_stable_wrong_paragraph(self):
        self.assertFalse(self._run(start_char=0, end_char=5, start_line=1, end_line=2))
