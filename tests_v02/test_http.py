import unittest
from unittest.mock import Mock

from fastapi.testclient import TestClient
from semantic_rag.api import make_app


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = Mock()
        self.engine.run.return_value = {'code': 'OK'}
        self.headers = {'Authorization':'Bearer local-test', 'X-Request-ID':'request-01'}
        self.client = TestClient(make_app(self.engine, 'local-test'), base_url='http://127.0.0.1')
        self.addCleanup(self.client.close)

    def test_boundaries(self):
        self.assertEqual(self.client.get('/health').status_code, 200)
        self.assertEqual(self.client.post('/v2/ask', json={'query':'x'}).status_code, 403)
        for raw, code in [(b'{}',422), (b'{"query":"x","query":"x"}',422), (b'x'*8193,413)]:
            with self.subTest(code=code):
                self.assertEqual(self.client.post('/v2/ask', headers=self.headers,
                                                   content=raw).status_code, code)
        self.engine.run.assert_not_called()

    def test_replay(self):
        for _ in range(2):
            result = self.client.post('/v2/ask', json={'query':'x'}, headers=self.headers)
            self.assertEqual(result.json()['code'], 'OK')
        self.engine.run.assert_called_once()
        result = self.client.post('/v2/ask', json={'query':'y'}, headers=self.headers)
        self.assertEqual(result.status_code, 409)

    def test_redaction(self):
        self.engine.run.side_effect = RuntimeError('private detail')
        result = self.client.post('/v2/search', json={'query':'x'}, headers=self.headers)
        self.assertEqual(result.status_code, 500)
        self.assertNotIn('private detail', result.text)
