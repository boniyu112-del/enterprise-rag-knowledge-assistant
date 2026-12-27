"""Streamlit runtime through a real loopback Uvicorn socket."""
import os
import secrets
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import uvicorn
from streamlit.testing.v1 import AppTest

from semantic_rag.api import make_app
from semantic_rag.index import Index, snapshot
from semantic_rag.provider import Fake
from semantic_rag.retrieve import Engine


class InterfaceTests(unittest.TestCase):
    def test_form(self):
        root = Path(__file__).resolve().parents[1] / 'data' / 'synthetic'
        provider = Fake()
        token = secrets.token_hex(32)
        with tempfile.TemporaryDirectory() as path, socket.socket() as sock:
            store = Index(Path(path), provider)
            try:
                store.build(snapshot(root))
                engine = Engine(root, store, provider)
                sock.bind(('127.0.0.1', 0))
                port = sock.getsockname()[1]
                config = uvicorn.Config(make_app(engine, token), log_level='error',
                                        access_log=False, ws='none')
                server = uvicorn.Server(config)
                thread = threading.Thread(target=server.run, kwargs={'sockets':[sock]}, daemon=True)
                thread.start()
                try:
                    for _ in range(100):
                        if server.started:
                            break
                        time.sleep(.05)
                    self.assertTrue(server.started)
                    with patch.dict(os.environ, RAG_PORT=str(port), RAG_LOCAL_TOKEN=token):
                        ui = AppTest.from_file(str(root.parents[1] / 'semantic_rag' / 'ui.py'), default_timeout=15).run()
                        self.assertFalse(ui.exception)
                        self.assertEqual(len(ui.text_input), 1)
                        ui.text_input[0].set_value('recovery checklist')
                        ui.button[0].click().run()
                        self.assertFalse(ui.exception)
                        self.assertIn('Recovery checklist', str(ui.text.values))
                        self.assertIn('it_incident.md', str(ui.text.values))
                        ui.run()
                        self.assertEqual(provider.calls['generation'], 1)
                        ui.text_input[0].set_value('satellite telemetry')
                        ui.button[0].click().run()
                        self.assertIn('NO_MATCH', str(ui.text.values))
                        self.assertEqual(provider.calls['generation'], 1)
                        print('UI: Recovery checklist -> it_incident.md, NO_MATCH, calls', provider.calls)
                finally:
                    server.should_exit = True
                    thread.join(10)
            finally:
                store.close()
