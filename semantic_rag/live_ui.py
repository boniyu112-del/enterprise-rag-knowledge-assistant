"""F07: local Streamlit runtime and loopback HTTP, no external browser."""
import json
import os
import secrets
import socket
import threading
import time
from pathlib import Path

import uvicorn
from streamlit.testing.v1 import AppTest

from .api import make_app
from .core import Fault


def verify_ui(engine, emit) -> None:
    token = secrets.token_hex(32)
    live = not getattr(engine.generator, "offline", True)
    app = make_app(engine, token)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        config = uvicorn.Config(app, log_level="error", access_log=False, ws="none")
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        settings = dict(RAG_PORT=str(sock.getsockname()[1]), RAG_LOCAL_TOKEN=token,
                        RAG_SESSION="official" if live else "simulated")
        previous = {key: os.environ.get(key) for key in settings}
        try:
            os.environ.update(settings)
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.05)
            if not server.started:
                raise Fault("STARTUP_FAILED")
            ui = AppTest.from_file(str(Path(__file__).with_name("ui.py")), default_timeout=40).run()
            start = engine.generator.calls["generation"]
            for query, expected in [("recovery checklist", "OK"), ("satellite telemetry", "NO_MATCH")]:
                ui.selectbox[0].select(query)
                ui.button[0].click().run()
                lines = ui.text.values
                ok = not ui.exception and expected in lines
                if expected == "OK":
                    ok = ok and "it_incident.md" in str(lines) and "Citations:" in str(lines)
                emit(json.dumps(dict(ui=query, live=live, expected=expected, passed=ok)))
                if not ok:
                    raise Fault("UI_CHECK_FAILED")
                ui.run()
                if ui.exception or engine.generator.calls["generation"] != start + 1:
                    raise Fault("UI_CALL_COUNT")
        finally:
            for key, old in previous.items():
                if old is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = old
            server.should_exit = True
            thread.join(35)
