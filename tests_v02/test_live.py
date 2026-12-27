"""Exercise the live policy with SDK in-memory transport, never a real key."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx2
from semantic_rag.budget import Ledger
from semantic_rag.core import Fault
from semantic_rag.live import Official
from semantic_rag.cases import approved_texts


class LiveGuardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ledger = Ledger(Path(tmp.name) / "budget.db")
        self.routes = []
        self.mock = httpx2.MockTransport(self.handle)
        self.provider = Official(self.ledger, mock=self.mock)
        self.addCleanup(self.provider.__exit__, None, None, None)

    def handle(self, request):
        self.routes.append(request.url.path)
        self.assertEqual(request.url.host, "api.openai.com")
        if request.method == "GET":
            return httpx2.Response(200, json={"id": request.url.path.split("/")[-1]})
        payload = json.loads(request.content)
        if request.url.path == "/v1/embeddings":
            return httpx2.Response(200, json=dict(model=payload['model'],
                data=[dict(index=i, embedding=[1.] * 1536, object="embedding")
                      for i, _ in enumerate(payload['input'])],
                usage=dict(prompt_tokens=5, total_tokens=5)))
        self.assertEqual(request.url.path, "/v1/responses")
        self.assertFalse(payload['store'])
        self.assertFalse(payload['tools'])
        quote = json.loads(payload["input"])["evidence"]["S1"]
        reply = dict(decision="answer", reason="supported",
                     claims=[dict(text=quote, evidence=[dict(id="S1", quote=quote)])])
        return httpx2.Response(200, json=dict(
            id="resp_mock", model=payload["model"], status="completed", object="response",
            usage=dict(input_tokens=300, output_tokens=90, total_tokens=390),
            output=[dict(type="message", id="msg_mock", role="assistant", status="completed",
                         content=[dict(type="output_text", text=json.dumps(reply), annotations=[])])]))

    def test_interface_integration(self):
        from semantic_rag.live_ui import verify_ui
        from semantic_rag.cases import ROOT
        from semantic_rag.retrieve import Engine
        from semantic_rag.index import Index, snapshot
        from semantic_rag.provider import Fake

        from streamlit.testing.v1 import AppTest
        from semantic_rag.cases import QUESTIONS
        with patch.dict("os.environ", RAG_SESSION="simulated"):
            screen = AppTest.from_file(str(ROOT.parents[1]/"semantic_rag/ui.py")).run()
            self.assertEqual(screen.selectbox[0].options, list(QUESTIONS))
        self.provider.verify()
        with tempfile.TemporaryDirectory() as folder:
            db = Index(Path(folder), Fake())
            try:
                db.build(snapshot(ROOT))
                records = []
                verify_ui(Engine(ROOT, db, self.provider), records.append)
                self.assertEqual(len(records), 2)
                self.assertTrue(all(not json.loads(r)['live'] for r in records))
            finally:
                db.close()

    def test_no_unverified_request(self):
        with self.assertRaises(Fault):
            self.provider.embed(["最小权限"], purpose="query")
        self.assertFalse(self.routes)

    def test_denied_egress(self):
        self.provider.verify()
        for text, kind in [('unlisted query','query'), ('outside','document')]:
            with self.subTest(kind=kind), self.assertRaises(Fault):
                self.provider.embed([text], purpose=kind)
        with self.assertRaises(Fault):
            self.provider.generate('最小权限', ['private fragment'])
        self.assertEqual(len(self.routes), 2)

    def test_usage_and_cache(self):
        self.provider.verify()
        for _ in range(2):
            self.provider.embed(['最小权限'], purpose='query')
        text = next(t for t in approved_texts() if t.startswith('## 最小权限'))
        self.provider.generate('最小权限', [text])
        self.assertEqual(len(self.routes), 4)
        self.assertEqual(self.ledger.summary()['nano_usd'], 630100)

    def test_transport_failure_preserves_reservation(self):
        self.provider.verify()
        with patch.object(self.mock, 'handle_request', side_effect=httpx2.ReadTimeout('local')) as send:
            with self.assertRaises(Fault):
                self.provider.embed(['最小权限'], purpose='query')
            self.assertEqual(send.call_count, 1)
            self.assertGreater(self.ledger.summary()['held'], 0)
