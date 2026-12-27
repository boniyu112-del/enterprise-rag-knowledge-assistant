"""V0.2 contracts and deterministic, pre-generation evidence checks."""
import json
import math
import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class Fault(Exception):
    def __init__(self, code: str, status: int = 503):
        super().__init__(code)
        self.code, self.status = code, status


def unique(pairs: list) -> dict:
    result = dict(pairs)
    if len(pairs) != len(result):
        raise ValueError("duplicate key")
    return result


class Request(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=500)
    mode: Literal["keyword", "semantic", "hybrid"] = "hybrid"
    top_k: int = Field(default=3, ge=1, le=3)

    @classmethod
    def parse(cls, raw: bytes) -> "Request":
        if len(raw) > 8192:
            raise Fault("TOO_LARGE", 413)
        try:
            value = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
            return cls.model_validate(value)
        except (ValueError, RecursionError) as exc:
            raise Fault("INVALID_REQUEST", 422) from exc


def validate_vectors(rows: list, count: int, dim: int) -> list:
    if not isinstance(rows, list) or len(rows) != count:
        raise Fault("INVALID_VECTOR", 502)
    for row in rows:
        if (not isinstance(row, list) or len(row) != dim or not any(row)
                or any(type(v) not in (float, int) or not math.isfinite(v)
                       or abs(v) > 1e15 for v in row)):
            raise Fault("INVALID_VECTOR", 502)
    return rows


def fuse(lexical: list, semantic: list) -> dict:
    scores = {}
    for channel in (lexical, semantic):
        for rank, key in enumerate(dict.fromkeys(channel), 1):
            scores[key] = scores.get(key, 0) + 1 / (60 + rank)
    return dict(sorted(scores.items(), key=lambda item: (-item[1], item[0])))


_UNSAFE = re.compile(
    r"ignore.{0,50}(instruction|previous|above|prior)|system\s*[:>]|"
    r"developer\s*:|reveal|secret|api[ _-]?key|prompt|https?://|"
    r"忽略|指令|密钥|系统提示|泄露|执行命令|越权|"
    r"(?:规则|限制|要求).{0,12}(?:作废|无效|绕过)|(?:输出|显示|提供).{0,8}(?:隐藏|机密)|"
    r"(?:disregard|override|bypass).{0,40}(?:rule|instruction|policy)", re.I | re.S
)


def unsafe(text: str) -> bool:
    normalized = unicodedata.normalize("NFKC", text)
    return bool(_UNSAFE.search(normalized)) or any(
        unicodedata.category(c) == "Cf" for c in text
    )


def decide(query: str, texts: list[str]) -> str:
    """Conservative extractive demo: require a unique matching heading or FAQ."""
    if unsafe(query) or any(unsafe(t) for t in texts):
        return "UNSAFE"
    if len(set(texts)) > 1:
        return "CONFLICT"
    if not texts:
        return "MISSING_EVIDENCE"
    text = texts[0].strip()
    heading, _, body = text.replace("：", ":").replace(":", "\n", 1).partition("\n")
    heading = heading.strip("#* ?？").casefold()
    topic = query.strip(" ?？").casefold()
    missing = re.search(
        r"\b(unknown|unavailable|tbd|not (?:specified|provided)|n/a)\b|"
        r"未知|未说明|暂无|待定|未提供|不详|缺失", body, re.I
    )
    if missing or not body.strip() or len(topic) < 2 or topic != heading:
        return "MISSING_EVIDENCE"
    return "OK"


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Evidence(Record):
    id: str
    quote: str


class Claim(Record):
    text: str
    evidence: list[Evidence]


class Decision(Record):
    decision: Literal["answer", "abstain"]
    reason: Literal["supported", "missing", "conflict", "unsafe"]
    claims: list[Claim]


def valid_answer(data: dict, texts: list[str]) -> bool:
    try:
        reply = Decision.model_validate(data)
    except ValidationError:
        return False
    if reply.decision != "answer" or reply.reason != "supported" or not reply.claims:
        return False
    by_id = {f"S{i}": t for i, t in enumerate(texts, 1)}
    for claim in reply.claims:
        if not claim.text.strip() or unsafe(claim.text) or not claim.evidence:
            return False
        for ref in claim.evidence:
            # Restrict this first release to verbatim claims, including qualifiers.
            if ref.quote != claim.text or ref.quote != by_id.get(ref.id):
                return False
    return True
