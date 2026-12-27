"""D02: T10 (FR-03) and T11 (FR-02, FR-03), local request parsing only."""

import json
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from fixtures import BAD_REQUESTS, INVALID_NUMBERS


class RequestTests(unittest.TestCase):
    def setUp(self) -> None:
        # Keep discovery independent of the availability of the SUT.
        from contract import parse_request
        from models import RequestError, SearchRequest

        self.parse = parse_request
        self.error = RequestError
        self.request = SearchRequest
        self.assertTrue(issubclass(RequestError, ValueError))

    def check_request(self, payload: object, expected: str | tuple) -> None:
        case = self.subTest(payload=ascii(payload), expected=expected)
        with case, ExitStack() as stack:
            guards = []
            targets = ("builtins.open", "io.open", "os.open", "os.scandir", "os.listdir")
            for target in targets:
                guard = stack.enter_context(
                    patch(target, side_effect=AssertionError(f"unexpected I/O: {target}"))
                )
                guards.append(guard)

            if isinstance(expected, str):
                with self.assertRaises(self.error) as caught:
                    self.parse(payload)
                exc = caught.exception
                # SPEC defines the code, but does not prescribe its storage.
                if hasattr(exc, "code"):
                    self.assertEqual(exc.code, expected)
                else:
                    self.assertIn(expected, exc.args)
            else:
                result = self.parse(payload)
                self.assertIsInstance(result, self.request)
                values = (
                    result.query, result.top_k, result.chunk_size, result.chunk_overlap
                )
                self.assertEqual(values, expected)
                self.assertEqual(tuple(map(type, values)), (str, int, int, int))

            for guard in guards:
                guard.assert_not_called()

    def test_t10_valid_unicode_and_defaults(self) -> None:
        query = "员工 🌐 Cafe\u0301 RAG"
        self.check_request(json.dumps({"query": query}), (query, 3, 500, 0))

    def test_t10_missing_null_empty_whitespace_and_surrogate(self) -> None:
        for payload, code in BAD_REQUESTS:
            if code in {"INVALID_QUERY", "EMPTY_QUERY"}:
                self.check_request(payload, code)
        for query in ("\t\r\n", "\u00a0\u3000 ", "  "):
            self.check_request(json.dumps({"query": query}), "EMPTY_QUERY")
        for query in ("\udfff", "before\ud800after"):
            self.check_request(json.dumps({"query": query}), "INVALID_QUERY")

    def test_t10_non_string_query(self) -> None:
        for query in (True, False, 0, 1.5, [], {}):
            self.check_request(json.dumps({"query": query}), "INVALID_QUERY")

    def test_t10_envelope_before_query(self) -> None:
        for payload in (None, b'{"query":"x"}', {}, 0, False, "", "{"):
            self.check_request(payload, "INVALID_JSON")
        for payload in ('{"query":null,"query":""}', '{"extra":NaN,"query":null}'):
            self.check_request(payload, "INVALID_JSON")
        for payload in ("null", "[]", '"x"', '{"Query":""}', '{"query":null,"extra":1}'):
            self.check_request(payload, "INVALID_REQUEST")

    def test_t11_valid_bounds_and_partial_defaults(self) -> None:
        self.check_request(
            '{"query":"x","chunk_overlap":0,"chunk_size":1,"top_k":1}',
            ("x", 1, 1, 0),
        )
        self.check_request('{"query":"x","top_k":4}', ("x", 4, 500, 0))
        self.check_request('{"query":"x","chunk_size":501}', ("x", 3, 501, 0))

    def check_numbers(self, field: str, extra: tuple) -> None:
        values, code = INVALID_NUMBERS[field]
        for value in (*values, *extra, [], {}):
            self.check_request(json.dumps({"query": "x", field: value}), code)

    def test_t11_invalid_top_k(self) -> None:
        self.check_numbers("top_k", (True, 1.0, ""))

    def test_t11_invalid_chunk_size(self) -> None:
        self.check_numbers("chunk_size", (False, 500.0, ""))

    def test_t11_invalid_overlap(self) -> None:
        self.check_numbers("chunk_overlap", (True, 0.5, ""))

    def test_t11_nonfinite_before_numeric_validation(self) -> None:
        for token in ("NaN", "Infinity", "-Infinity"):
            self.check_request(
                '{"query":"x","top_k":0,"chunk_overlap":' + token + "}",
                "INVALID_JSON",
            )

    def test_t11_multiple_errors_in_reverse_field_order(self) -> None:
        invalid = {"chunk_overlap": 1, "chunk_size": 0, "top_k": False}
        cases = ((None, "INVALID_QUERY"), (" ", "EMPTY_QUERY"), ("x", "INVALID_TOP_K"))
        for query, code in cases:
            self.check_request(json.dumps({**invalid, "query": query}), code)
        self.check_request(
            '{"chunk_overlap":false,"chunk_size":null,"query":"x"}',
            "INVALID_CHUNK_SIZE",
        )
