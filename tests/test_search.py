"""D07 entry-point contracts, FR-01 through FR-05, especially T09 and T13."""

import json
import os
import unittest
from dataclasses import asdict
from importlib.util import find_spec
from unittest.mock import patch

import contract
import loader
import models
from fixtures import (
    BAD_REQUESTS, BASE, DENIED, EMPTY, INVALID_NUMBERS,
    LOADING, MIXED, MIXED_ISSUES, POSITIONS, SAFETY, TIES, TIES_TOP3,
    sample_project,
)
from models import SearchRequest


MESSAGES = {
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
    "NO_MATCH": "证据不足，未找到相关资料。",
    "OK": "",
}


def expected(status, code, issues=(), results=()):
    return dict(status=status, code=code, message=MESSAGES[code],
                results=list(results),
                issues=[dict(path=p, code=c) for p, c in issues])


def hit(path, text, score, number=1, start=0, first=1, last=1):
    return dict(score=score, source=dict(
        path=path, text=text, chunk_id=number, start_char=start,
        end_char=start + len(text), start_line=first, end_line=last,
    ))


class SearchTests(unittest.TestCase):
    def _root(self, files, *, safety=False):
        project = self.enterContext(sample_project(files, safety=safety))
        self.enterContext(patch.object(loader, "__file__", str(project / "loader.py")))
        return project / "data" / "synthetic"

    def _json(self, root, payload):
        self.assertTrue(callable(getattr(contract, "search_json", None)),
                        "missing contract.search_json")
        raw = contract.search_json(payload, root=root)
        self.assertIsInstance(raw, str)
        self.assertFalse(raw.startswith("\ufeff"))
        value = json.loads(raw)
        for item in value["results"]:
            self.assertIs(type(item["score"]), int)
            for key in ("chunk_id", "start_char", "end_char", "start_line", "end_line"):
                self.assertIs(type(item["source"][key]), int)
        return value

    def _typed(self, root, request):
        self.assertIsNotNone(find_spec("service"), "missing service")
        import service

        response = service.search(request, root=root)
        self.assertIsInstance(response, models.SearchResponse)
        self.assertIsInstance(response.results, tuple)
        self.assertIsInstance(response.issues, tuple)
        for item in response.results:
            self.assertIsInstance(item, models.Hit)
            self.assertIsInstance(item.source, models.Chunk)
        for issue in response.issues:
            self.assertIsInstance(issue, models.Issue)
        return json.loads(json.dumps(asdict(response)))

    def _both(self, root, query, wanted, **options):
        request = SearchRequest(query, **options)
        self.assertEqual(self._json(root, json.dumps(dict(query=query, **options))), wanted)
        self.assertEqual(self._typed(root, request), wanted)

    def test_t10_t11_json_priority_before_access(self):
        root = self._root(None)
        cases = BAD_REQUESTS + (
            ("{", "INVALID_JSON"), ("[]", "INVALID_REQUEST"),
            ('{"query":"q","top_k":NaN}', "INVALID_JSON"),
            ('{"root":"x","query":null}', "INVALID_REQUEST"),
            ('{"query":"","top_k":0}', "EMPTY_QUERY"),
            ('{"query":"x","chunk_size":0,"chunk_overlap":1}', "INVALID_CHUNK_SIZE"),
            ('{"query":"x","chunk_overlap":false}', "INVALID_OVERLAP"),
        )
        with patch.object(loader, "load_documents", side_effect=AssertionError("read")), \
                patch.object(os, "scandir", side_effect=AssertionError("scan")):
            for payload, code in cases:
                with self.subTest(payload=payload):
                    self.assertEqual(self._json(root, payload),
                                     expected("invalid_request", code))

    def test_t10_t11_typed_revalidation_before_access(self):
        root = self._root(None)
        cases = [("query", " ", "EMPTY_QUERY"), ("query", None, "INVALID_QUERY")]
        cases.extend((key, values[0], code)
                     for key, (values, code) in INVALID_NUMBERS.items())
        with patch.object(loader, "load_documents", side_effect=AssertionError("read")), \
                patch.object(os, "scandir", side_effect=AssertionError("scan")):
            for key, value, code in cases:
                with self.subTest(key=key, code=code):
                    request = SearchRequest("q")
                    object.__setattr__(request, key, value)
                    self.assertEqual(self._typed(root, request),
                                     expected("invalid_request", code))

    def test_t03_t12_root_errors(self):
        root = self._root(None)
        for path, code in ((root, "ROOT_UNAVAILABLE"), (root.parent, "UNSAFE_ROOT")):
            with self.subTest(code=code):
                self._both(path, "q", expected("load_error", code))

    def test_t03_load_priority(self):
        empty = tuple((p, "EMPTY_DOCUMENT") for p in sorted(EMPTY))
        bad = (("A.md", "INVALID_UTF8"),)
        cases = [
            ({}, "EMPTY_CORPUS", ()), (EMPTY, "EMPTY_CORPUS", empty),
            ({"A.md": b"\xff"}, "LOAD_FAILED", bad),
            ({"A.md": b"\xff", **EMPTY}, "LOAD_FAILED", bad + empty),
        ]
        for files, code, issues in cases:
            with self.subTest(files=list(files)):
                self._both(self._root(files), "q", expected("load_error", code, issues))

    def test_t02_t09_partial_failure(self):
        root = self._root(MIXED)
        read = type(root).read_bytes

        def denied(path):
            if path == root / DENIED:
                raise PermissionError(str(path))
            return read(path)

        with patch.object(type(root), "read_bytes", denied):
            good = hit("good.txt", MIXED["good.txt"], 1)
            self._both(root, "合法", expected("ok", "OK", MIXED_ISSUES, [good]))
            self._both(root, "育儿假", expected("no_match", "NO_MATCH", MIXED_ISSUES))

    def test_t06_t07_t09_t13_examples(self):
        root = self._root(BASE)
        a = hit("A.md", BASE["A.md"], 2)
        b = hit("B.txt", BASE["B.txt"], 1)
        self._both(root, "报销 发票 报销", expected("ok", "OK", results=[a, b]))
        self._both(root, "报销 发票", expected("ok", "OK", results=[a]), top_k=1)
        self._both(root, "育儿假", expected("no_match", "NO_MATCH"))

    def test_t13_exact_spec_payload(self):
        root = self._root({"A.md": BASE["A.md"]})
        payload = '{"query":"报销 发票 报销","top_k":3,"chunk_size":500,"chunk_overlap":0}'
        self.assertEqual(self._json(root, payload), expected(
            "ok", "OK", results=[hit("A.md", BASE["A.md"], 2)]))

    def test_t01_t05_t13_original_text(self):
        root = self._root(LOADING)
        item = hit("nested/intro.Md", "# Intro\r\n**FAQ**", 2, last=2)
        self._both(root, "intro faq", expected("ok", "OK", results=[item]))

    def test_t04_t05_t14_boundaries(self):
        root = self._root({"cross.txt": POSITIONS["cross.txt"]})
        self._both(root, "报销", expected("no_match", "NO_MATCH"))
        item = hit("cross.txt", "销", 1, number=2, start=500)
        self._both(root, "销", expected("ok", "OK", results=[item]))
        self._both(root, "报销", expected("no_match", "NO_MATCH"), chunk_size=1)

    def test_t05_custom_size(self):
        root = self._root({"x.md": "甲\r\n乙\r\n\r\n丙丁戊"})
        item = hit("x.md", "戊", 1, number=4, start=10, first=4, last=4)
        self._both(root, "戊", expected("ok", "OK", results=[item]), chunk_size=2)

    def test_t08_repeat_default_order(self):
        root = self._root(TIES)
        for attempt in range(3):
            result = self._json(root, '{"query":"同分"}')
            self.assertEqual(tuple((h["source"]["path"], h["source"]["chunk_id"])
                                   for h in result["results"]), TIES_TOP3)
            if attempt == 0:
                first = result
            self.assertEqual(result, first)

    def test_t12_no_external_source(self):
        root = self._root(SAFETY, safety=True)
        self._both(root, "虚构哨兵", expected("no_match", "NO_MATCH"))
