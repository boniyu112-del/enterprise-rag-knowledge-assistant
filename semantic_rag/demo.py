"""Run both loopback services with one offline provider and a process token."""
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import uvicorn

from .api import make_app
from .index import Index, snapshot
from .provider import Fake
from .retrieve import Engine


def main() -> None:
    os.environ["ANONYMIZED_TELEMETRY"] = "False"
    os.environ["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"
    root = Path(__file__).resolve().parents[1] / "data" / "synthetic"
    folder = Path.home() / ".rag-lab" / "v02-offline"
    provider = Fake()
    token = secrets.token_hex(32)
    db = Index(folder, provider)
    try:
        db.build(snapshot(root))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            app = make_app(Engine(root, db, provider), token)
            server = uvicorn.Server(uvicorn.Config(app, access_log=False, ws="none"))
            thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
            thread.start()
            try:
                for _ in range(100):
                    if server.started:
                        break
                    time.sleep(0.05)
                if not server.started:
                    raise RuntimeError("Local API failed to start")
                os.environ["RAG_LOCAL_TOKEN"] = token
                os.environ["RAG_PORT"] = str(port)
                subprocess.run([
                    sys.executable, "-B", "-m", "streamlit", "run",
                    str(Path(__file__).with_name("ui.py")), "--server.address=127.0.0.1",
                    "--server.port=8501", "--browser.gatherUsageStats=false",
                    "--server.headless=true", "--server.fileWatcherType=none",
                ], check=True)
            finally:
                server.should_exit = True
                thread.join()
    finally:
        db.close()


if __name__ == "__main__":
    main()
