"""D06 keyword retrieval: FR-03, FR-04 and NFR-02."""

import unittest
from importlib.util import find_spec

import models
from chunking import split_document
from fixtures import BASE, BASE_GOLD, TIES, TIES_TOP3, WORD_CASES
from models import Document, RequestError


def _chunks(files):
    return tuple(chunk for path, text in files.items()
                 for chunk in split_document(Document(path, text)))


class RetrievalTests(unittest.TestCase):
    def setUp(self) -> None:
        self.assertIsNotNone(find_spec("retrieval"), "Missing SPEC module: retrieval")
        import retrieval
        self.api = retrieval

    def test_t07_parse_stable_casefold(self) -> None:
        query = "  Straße\tRAG\u3000STRASSE\n报销流程 rag C++  "
        self.assertEqual(self.api.parse_keywords(query),
                         ("strasse", "rag", "报销流程", "c++"))

    def test_t07_and_t14_scoring(self) -> None:
        for text, query, score in WORD_CASES:
            with self.subTest(query=query, length=len(text)):
                words = self.api.parse_keywords(query)
                chunks = split_document(Document("A.md", text))
                scores = [self.api.score_chunk(c, words) for c in chunks]
                self.assertEqual(max(scores), score)
                if score == 0:
                    self.assertEqual(self.api.rank_chunks(chunks, words), ())

    def test_t07_literal_body_only(self) -> None:
        chunk, = _chunks({"secret.txt": "Straße C++ Ｂ"})
        self.assertEqual(self.api.score_chunk(chunk, ("strasse", "c++")), 2)
        for word in ("secret", ".*", "b"):
            with self.subTest(word=word):
                self.assertEqual(self.api.score_chunk(chunk, (word,)), 0)

    def test_t06_rank_and_limit(self) -> None:
        chunks = _chunks(BASE)
        for query, gold in BASE_GOLD.items():
            for k in (1, 2, 5):
                with self.subTest(query=query, k=k):
                    words = self.api.parse_keywords(query)
                    hits = self.api.rank_chunks(reversed(chunks), words, top_k=k)
                    self.assertIsInstance(hits, tuple)
                    self.assertEqual(tuple((h.source.path, h.source.chunk_id, h.score)
                                           for h in hits), gold[:k])
                    for hit in hits:
                        self.assertIsInstance(hit, models.Hit)
                        self.assertIn(hit.source, chunks)

    def test_t08_ties_and_sources(self) -> None:
        chunks = _chunks(TIES)
        by_id = {(c.path, c.chunk_id): c for c in chunks}
        expected = tuple((1, by_id[key]) for key in TIES_TOP3)
        for order in (chunks[::-1], chunks[5:] + chunks[:5], chunks):
            with self.subTest(first=order[0].path, number=order[0].chunk_id):
                hits = self.api.rank_chunks(iter(order), ("同分",))
                self.assertEqual(tuple((h.score, h.source) for h in hits), expected)

    def test_t08_score_before_original_path(self) -> None:
        chunks = _chunks({"a.md": "x", "Z.md": "x", "z.md": "x y"})
        hits = self.api.rank_chunks(chunks, ("x", "y"))
        self.assertEqual([h.source.path for h in hits], ["z.md", "Z.md", "a.md"])

    def test_direct_query_validation(self) -> None:
        for value, code in ((None, "INVALID_QUERY"), ("\ud800", "INVALID_QUERY"),
                            ("", "EMPTY_QUERY"), (" \u3000", "EMPTY_QUERY")):
            with self.subTest(value=value):
                with self.assertRaises(RequestError) as caught:
                    self.api.parse_keywords(value)
                self.assertEqual(caught.exception.code, code)

    def test_direct_empty_keywords(self) -> None:
        chunk, = _chunks({"A.md": "x"})
        for fn, arg in ((self.api.score_chunk, chunk), (self.api.rank_chunks, ())):
            with self.subTest(function=fn.__name__):
                with self.assertRaises(RequestError) as caught:
                    fn(arg, ())
                self.assertEqual(caught.exception.code, "EMPTY_QUERY")

    def test_direct_top_k_validation(self) -> None:
        for k in (0, -1, True, 1.5, "2", None):
            with self.subTest(k=k):
                with self.assertRaises(RequestError) as caught:
                    self.api.rank_chunks((), ("x",), top_k=k)
                self.assertEqual(caught.exception.code, "INVALID_TOP_K")
