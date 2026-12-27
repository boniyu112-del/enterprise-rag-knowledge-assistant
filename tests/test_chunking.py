"""D05: SPEC sections 1, 2 and 4. FR-02, FR-04, NFR-03."""

import unittest
from importlib.util import find_spec

import models
from fixtures import BOUNDARIES, LENGTHS, POSITIONS, SPANS
from models import Document


class ChunkingTests(unittest.TestCase):
    def _check(self, doc: Document, spans: tuple[tuple[int, int, int, int], ...],
               **options: int) -> None:
        self.assertIsNotNone(find_spec("chunking"), "Missing SPEC module: chunking")
        import chunking

        self.assertTrue(callable(getattr(chunking, "split_document", None)),
                        "Missing SPEC entry point: split_document")
        chunks = chunking.split_document(doc, **options)
        self.assertIsInstance(chunks, tuple)
        self.assertEqual(len(chunks), len(spans))
        covered = []
        for number, (chunk, span) in enumerate(zip(chunks, spans, strict=True), 1):
            self.assertIsInstance(chunk, models.Chunk)
            self.assertEqual(chunk.path, doc.path)
            self.assertEqual(chunk.chunk_id, number)
            self.assertEqual((chunk.start_char, chunk.end_char,
                              chunk.start_line, chunk.end_line), span)
            start, end = span[:2]
            self.assertEqual(chunk.text, doc.text[start:end])
            self.assertTrue(chunk.text.strip())
            covered.extend(i for i in range(start, end) if not doc.text[i].isspace())
        self.assertEqual(covered, [i for i, c in enumerate(doc.text) if not c.isspace()])

    def test_t04_default_boundaries(self) -> None:
        for size, lengths in LENGTHS.items():
            with self.subTest(size=size):
                path = f"{size}.txt"
                spans = tuple((i * 500, i * 500 + n, 1, 1)
                              for i, n in enumerate(lengths))
                self._check(Document(path, BOUNDARIES[path]), spans)

    def test_t05_original_positions(self) -> None:
        for name, spans in SPANS.items():
            with self.subTest(name=name):
                self._check(Document("Team/" + name, POSITIONS[name]), spans)

    def test_t05_split_combining_sequence(self) -> None:
        doc = Document("Team/Note.Md", "\U0001f310e\u0301\u7532")
        self._check(doc, ((0, 2, 1, 1), (2, 4, 1, 1)),
                    chunk_size=2, chunk_overlap=0)

    def test_t05_skip_blank_slice_without_renumbering_offsets(self) -> None:
        doc = Document("space.txt", "AB \tCD")
        self._check(doc, ((0, 2, 1, 1), (4, 6, 1, 1)), chunk_size=2)

    def test_t05_short_paragraphs_and_file_local_ids(self) -> None:
        for path in ("A.md", "nested/B.TXT", "A.md"):
            doc = Document(path, " A \n\u3000\nB\r\n")
            self._check(doc, ((0, 3, 1, 1), (6, 7, 3, 3)))
