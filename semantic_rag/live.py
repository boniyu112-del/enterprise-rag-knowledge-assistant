"""Only the explicitly selected, fixed-scope F round can access the official API."""
import json
import logging
import os
from collections import Counter
from pathlib import Path

import httpx2
from openai import OpenAI

from .budget import Ledger
from .cases import QUERIES, QUESTIONS, approved_texts
from .core import Fault, decide
from .provider import SDKProvider, _invoke

HOME = Path.home() / ".rag-lab" / "f-round-01"


def _credential() -> str:
    key = os.environ.get("OPENAI_API_KEY")
    if not key and os.name == "nt":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as env:
                key = winreg.QueryValueEx(env, "OPENAI_API_KEY")[0]
        except OSError:
            pass
    if not isinstance(key, str) or not key.isascii() or not key or not key.isprintable():
        raise Fault("MISSING_CREDENTIAL")
    return key


class Official(SDKProvider):
    def __init__(self, ledger: Ledger, *, mock=None):
        if mock is not None and not isinstance(mock, httpx2.MockTransport):
            raise Fault("TRANSPORT_DENIED")
        self.texts = approved_texts()
        self.ledger = ledger
        self.cache = {}
        self.calls = Counter()
        self.verified = False
        self.offline = mock is not None
        for name in ("openai", "httpx2", "httpcore2"):
            logging.getLogger(name).setLevel(logging.CRITICAL)
        key = "offline-placeholder" if self.offline else _credential()
        http = httpx2.Client(transport=mock, trust_env=False, follow_redirects=False,
                             event_hooks={"request": [self._guard]})
        self.client = OpenAI(api_key=key, base_url="https://api.openai.com/v1",
                             http_client=http, timeout=30, max_retries=0)

    def _guard(self, request):
        routes = {("GET", "/v1/models/" + m) for m in (self.model, self.generator)}
        if self.verified:
            routes.update({("POST", "/v1/embeddings"), ("POST", "/v1/responses")})
        if (request.url.scheme != "https" or request.url.host != "api.openai.com"
                or request.url.port not in (None, 443) or request.url.query
                or (request.method, request.url.path) not in routes):
            raise Fault("TRANSPORT_DENIED")

    def verify(self) -> None:
        if self.ledger.summary()["held"]:
            raise Fault("UNRESOLVED_CHARGE")
        for name in (self.model, self.generator):
            try:
                result = self.client.models.retrieve(name)
            except Exception:
                raise Fault("MODEL_ACCESS_UNVERIFIED") from None
            if result.id != name:
                raise Fault("MODEL_MISMATCH")
        self.verified = True

    def embed(self, texts: list[str], *, purpose: str = "document") -> list[list[float]]:
        if not self.verified or not texts:
            raise Fault("UNVERIFIED")
        if purpose == "document":
            if not set(texts) <= self.texts:
                raise Fault("UNAPPROVED_DOCUMENT")
        elif purpose == "query" and len(texts) == 1 and texts[0] in QUERIES:
            if texts[0] in self.cache:
                return [self.cache[texts[0]]]
        else:
            raise Fault("UNAPPROVED_QUERY")
        self._purpose = purpose
        rows = super().embed(texts, purpose=purpose)
        if purpose == "query":
            self.cache[texts[0]] = rows[0]
        return rows

    def generate(self, query: str, texts: list[str]) -> dict:
        if (not self.verified or query not in QUESTIONS or not 1 <= len(texts) <= 3
                or not set(texts) <= self.texts or decide(query, texts) != "OK"):
            raise Fault("UNAPPROVED_ANSWER")
        self._purpose = "generation"
        return super().generate(query, texts)

    def _send(self, create, **payload):
        kind = self._purpose
        if kind == "generation":
            payload["service_tier"] = "default"
            bound = 512 + len(json.dumps(payload, ensure_ascii=False).encode())
        else:
            bound = sum(len(t.encode()) + 8 for t in payload["input"])
        ticket = self.ledger.reserve(kind, bound)
        result = _invoke(create, **payload)
        if result.model != payload["model"] or not result.usage:
            raise Fault("UNCONFIRMED_USAGE")
        usage = result.usage
        if kind == "generation":
            if getattr(result, "service_tier", None) not in (None, "default"):
                raise Fault("UNCONFIRMED_TIER")
            if usage.total_tokens != usage.input_tokens + usage.output_tokens:
                raise Fault("UNCONFIRMED_USAGE")
            cached = getattr(usage.input_tokens_details, "cached_tokens", 0)
            self.ledger.settle(ticket, usage.input_tokens, usage.output_tokens, cached)
        else:
            if usage.total_tokens != usage.prompt_tokens:
                raise Fault("UNCONFIRMED_USAGE")
            self.ledger.settle(ticket, usage.prompt_tokens)
        return result
