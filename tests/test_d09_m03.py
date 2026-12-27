"""D09-M03: exact JSON integer scores, independent of source and recall."""

import json
import unittest
from pathlib import Path

if __package__:
    from . import benchmark
else:
    import benchmark


class ScoreTypeTests(unittest.TestCase):
    gold = (("A.md", 1, 1),)
    response = dict(status="ok", code="OK", message="", issues=[])

    def _accepts(self, score):
        return benchmark._matches(self.response, (("A.md", 1, score),), self.gold)

    def test_integer_one(self):
        self.assertTrue(self._accepts(1))

    def test_boolean_true(self):
        self.assertFalse(self._accepts(True))

    def test_boolean_false(self):
        self.assertFalse(self._accepts(False))

    def test_integral_float(self):
        self.assertFalse(self._accepts(1.0))

    def test_numeric_string(self):
        self.assertFalse(self._accepts("1"))

    def test_repeated_bad_score_with_valid_sources(self):
        reference = {}
        for path in ("A.md", "B.txt"):
            reference[path, 1] = dict(
                path=path, chunk_id=1, start_char=0, end_char=1,
                start_line=1, end_line=1, text="x",
            )
        gold = self.gold + (("B.txt", 1, 1),)
        for score in (True, False, 1.0, "1", 1):
            with self.subTest(score=repr(score)):
                payload = json.dumps(dict(self.response, results=[
                    dict(source=reference["A.md", 1], score=1),
                    dict(source=reference["B.txt", 1], score=score),
                ]))

                def search(request, *, root):
                    return payload

                row = benchmark._measure(Path("unused"), "x", gold, search,
                                         reference=reference)
                self.assertTrue(row["stable"])
                self.assertTrue(row["sources_ok"])
                self.assertEqual(row["counts"], [(2, 2)] * 5)
                self.assertIs(row["matches"], type(score) is int)

    def test_normal_scores_and_partial_recall(self):
        gold = (("A.md", 1, 2), ("B.txt", 1, 1))
        self.assertTrue(benchmark._matches(self.response, gold, gold))
        self.assertEqual(benchmark._counts(gold[:1], gold), (1, 2))
