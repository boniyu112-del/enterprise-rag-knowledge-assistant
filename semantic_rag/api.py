"""Single-worker, local-only interface. No cloud provider selection."""
import hashlib
import re
import secrets
import threading
from collections import OrderedDict
from time import perf_counter

from fastapi import FastAPI, Request as HTTPRequest
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .core import Fault, Request
from .retrieve import Engine


def make_app(engine: Engine, token: str) -> FastAPI:
    if not token:
        raise ValueError("local token required")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    history = OrderedDict()
    lock = threading.Lock()

    @app.get("/health")
    def health():
        return {"ready": True}

    def execute(key, digest, req, ask):
        with lock:
            if key in history:
                previous, result = history[key]
                if previous != digest:
                    raise Fault("ID_CONFLICT", 409)
                return result
            start = perf_counter()
            result = engine.run(req, ask=ask)
            result["elapsed_ms"] = round((perf_counter() - start) * 1000, 2)
            history[key] = (digest, result)
            if len(history) > 128:
                history.popitem(last=False)
            return result

    @app.post("/v2/search")
    @app.post("/v2/ask")
    async def submit(request: HTTPRequest):
        key = request.headers.get("x-request-id", secrets.token_hex(16))
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", key):
            return JSONResponse({"code": "INVALID_ID"}, 422)
        try:
            auth = request.headers.get("authorization", "")
            if not secrets.compare_digest(auth.encode(), ("Bearer " + token).encode()):
                raise Fault("FORBIDDEN", 403)
            data = bytearray()
            async for part in request.stream():
                if len(data) + len(part) > 8192:
                    raise Fault("TOO_LARGE", 413)
                data.extend(part)
            req = Request.parse(bytes(data))
            ask = request.url.path == "/v2/ask"
            digest = hashlib.sha256(request.url.path.encode() + data).digest()
            return await run_in_threadpool(execute, key, digest, req, ask)
        except Fault as exc:
            code, status = exc.code, exc.status
        except TimeoutError:
            code, status = "TIMEOUT", 504
        except Exception:
            code, status = "SERVICE_ERROR", 500
        return JSONResponse({"code": code, "request_id": key}, status)

    return app
