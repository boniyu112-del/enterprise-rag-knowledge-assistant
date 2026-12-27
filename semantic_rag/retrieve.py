"""Retrieval orchestration. Keep all source identities server-side."""
from dataclasses import asdict
from pathlib import Path

from retrieval import parse_keywords, rank_chunks

from .core import Request, decide, fuse, unsafe, valid_answer
from .index import Index, snapshot
from .provider import Generator


class Engine:
    def __init__(self, root: Path, index: Index, generator: Generator):
        self.root, self.index, self.generator = root, index, generator

    def run(self, request: Request, ask: bool) -> dict:
        results = []
        out = dict(status="ok", code="OK", message="", results=results, claims=[],
                   generation_called=False, embedding_called=False, offline=getattr(self.generator, "offline", True))

        def refuse(reason: str) -> dict:
            return dict(out, status="insufficient", code=reason,
                        message="证据不足或存在风险，无法安全回答。")

        if unsafe(request.query):
            return refuse("UNSAFE")
        snap = snapshot(self.root)
        chunks = {(c.path, c.chunk_id): c for c in snap.chunks.values()}
        lexical, vector = {}, {}
        if request.mode != "semantic":
            hits = rank_chunks(chunks.values(), parse_keywords(request.query), top_k=10)
            lexical = {(hit.source.path, hit.source.chunk_id): hit.score for hit in hits}
        if request.mode != "keyword":
            previous = self.index.provider.calls["query"]
            vector = dict(self.index.query(snap, request.query))
            out["embedding_called"] = self.index.provider.calls["query"] > previous
        scores = (fuse(list(lexical), list(vector)) if request.mode == "hybrid"
                  else lexical or vector)
        if not scores:
            return dict(out, status="no_match", code="NO_MATCH",
                        message="证据不足，未找到相关资料。")
        for i, key in enumerate(list(scores)[:request.top_k], 1):
            results.append(dict(
                id=f"S{i}", source=asdict(chunks[key]), score=scores[key],
                keyword_score=lexical.get(key), similarity=vector.get(key),
                keyword_rank=list(lexical).index(key)+1 if key in lexical else None,
                semantic_rank=list(vector).index(key)+1 if key in vector else None,
            ))
        if not ask:
            return out
        # Check competing evidence even when the caller requests just one hit.
        texts = [chunks[key].text for key in scores]
        reason = decide(request.query, texts)
        if reason != "OK":
            return refuse(reason)
        evidence = texts[:request.top_k]
        out["generation_called"] = True
        reply = self.generator.generate(request.query, evidence)
        if not valid_answer(reply, evidence):
            return refuse("INVALID_EVIDENCE")
        return dict(out, claims=reply["claims"])
