"""Single-writer snapshot publication for a small trusted local corpus."""
import hashlib
import json
import math
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

import loader
from chunking import split_document
from models import Chunk, CorpusError

from .core import Fault, validate_vectors
from .provider import Embeddings


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


@dataclass(frozen=True)
class Snapshot:
    fingerprint: str
    chunks: dict[str, Chunk]


def snapshot(root: Path) -> Snapshot:
    try:
        report = loader.load_documents(root)
        if not report.documents or report.issues:
            raise Fault("CORPUS_INCOMPLETE")
        files = []
        chunks = {}
        for doc in report.documents:
            raw = (root / doc.path).read_bytes()
            if raw.decode("utf-8-sig") != doc.text:
                raise Fault("CORPUS_CHANGED")
            files.append((doc.path, hashlib.sha256(raw).hexdigest()))
            for c in split_document(doc):
                if doc.text[c.start_char:c.end_char] != c.text:
                    raise Fault("SOURCE_MISMATCH")
                chunks[digest([c.path, c.chunk_id])] = c
        return Snapshot(digest([files, 500, 0]), chunks)
    except (CorpusError, OSError, UnicodeError) as exc:
        raise Fault("CORPUS_UNAVAILABLE") from exc


def metadata(chunk: Chunk) -> dict:
    row = asdict(chunk)
    row["hash"] = digest(row.pop("text"))
    return row


class Index:
    def __init__(self, path: Path, provider: Embeddings):
        import chromadb
        from chromadb.config import Settings

        path.mkdir(parents=True, exist_ok=True)
        self.manifest = path / "active.json"
        self.provider = provider
        self.client = chromadb.PersistentClient(
            path=str(path), settings=Settings(anonymized_telemetry=False)
        )

    def close(self) -> None:
        if self.client is not None:
            self.client.close()
            self.client = None

    def _config(self) -> dict:
        return dict(model=self.provider.model, dim=self.provider.dim,
                    metric="cosine", version=1)

    def _read(self) -> tuple:
        from chromadb.errors import NotFoundError

        try:
            data = json.loads(self.manifest.read_bytes())
            if not isinstance(data, dict) or set(data) != {"name", "snapshot", "config"}:
                raise Fault("INDEX_NOT_READY")
            coll = self.client.get_collection(data["name"], embedding_function=None)
            return data, coll
        except (OSError, ValueError, KeyError, TypeError, NotFoundError) as exc:
            raise Fault("INDEX_NOT_READY") from exc

    def _check(self, coll, snap: Snapshot) -> None:
        actual = coll.get(include=["metadatas"])
        if dict(zip(actual["ids"], actual["metadatas"], strict=True)) != {
            k: metadata(c) for k, c in snap.chunks.items()
        }:
            raise Fault("INDEX_NOT_READY")

    def build(self, snap: Snapshot) -> None:
        config = self._config()
        cache = {}
        if self.manifest.exists():
            active, prev = self._read()
            if active["config"] == config:
                if active["snapshot"] == snap.fingerprint:
                    self._check(prev, snap)
                    return
                old = prev.get(include=["metadatas", "embeddings"])
                cache = {m["hash"]: v.tolist() for m, v in
                         zip(old["metadatas"], old["embeddings"], strict=True)}

        meta = [metadata(c) for c in snap.chunks.values()]
        missing = {digest(c.text): c.text for c in snap.chunks.values()
                   if digest(c.text) not in cache}
        if missing:
            rows = self.provider.embed(list(missing.values()), purpose="document")
            validate_vectors(rows, len(missing), self.provider.dim)
            cache.update(zip(missing, rows, strict=True))
        rows = [cache[m["hash"]] for m in meta]
        validate_vectors(rows, len(meta), self.provider.dim)
        name = "rag-" + uuid.uuid4().hex
        coll = self.client.create_collection(
            name, embedding_function=None, configuration={"hnsw": {"space": "cosine"}}
        )
        coll.upsert(ids=list(snap.chunks), embeddings=rows, metadatas=meta)
        self._check(coll, snap)
        tmp = self.manifest.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(name=name, snapshot=snap.fingerprint,
                                       config=config)), encoding="utf8")
        tmp.replace(self.manifest)

    def query(self, snap: Snapshot, query: str) -> list:
        active, coll = self._read()
        if active["snapshot"] != snap.fingerprint or active["config"] != self._config():
            raise Fault("INDEX_NOT_READY")
        self._check(coll, snap)
        threshold = self.provider.threshold
        if threshold is None:
            raise Fault("THRESHOLD_REQUIRED")
        vec = self.provider.embed([query], purpose="query")
        validate_vectors(vec, 1, self.provider.dim)
        result = coll.query(query_embeddings=vec, n_results=min(10, len(snap.chunks)),
                            include=["distances"])
        hits = []
        for key, dist in zip(result["ids"][0], result["distances"][0], strict=True):
            if key not in snap.chunks or not math.isfinite(dist):
                raise Fault("INDEX_NOT_READY")
            c = snap.chunks[key]
            if 1 - dist >= threshold:
                hits.append(((c.path, c.chunk_id), 1 - dist))
        return sorted(hits, key=lambda item: (-item[1], item[0]))
