# Enterprise RAG Knowledge Assistant

**A Python engineering portfolio demonstrating evidence-grounded retrieval, API integration design, and offline validation.**

Python 3.13 · FastAPI · Streamlit · ChromaDB · OpenAI SDK · SQLite · unittest

**Status:** V0.1 offline baseline accepted · V0.2 implementation and offline tests completed · Live OpenAI validation **not performed** · Production deployment **not performed**

[Baseline acceptance](docs/FINAL_ACCEPTANCE_REPORT.md) · [V0.2 requirements](docs/v0.2/PRD.md) · [V0.2 evaluation evidence](docs/v0.2/RESULTS.md) · [Engineering history](docs/TASKS.md)

## Project overview

This portfolio project explores the engineering of an enterprise knowledge assistant using five **synthetic** English and Chinese documents. It evolved from a dependency-free, auditable keyword-search baseline (V0.1) into a modular RAG application (V0.2) with semantic and hybrid retrieval, vector storage, an LLM integration adapter, a local API, and a demonstration UI.

The emphasis is on reproducible behavior, traceable source evidence, explicit failure states, bounded external requests, and clear separation between **implemented functionality** and **independently verified real-model performance**.

## Key capabilities

| Area | Implementation | Validation boundary |
|---|---|---|
| Offline keyword search | Deterministic ranking over local TXT/Markdown documents | V0.1 Windows/Linux tests and fixed-corpus evaluation |
| Evidence tracing | Source path, chunk identifier, character offsets, and line ranges | V0.1 regression and source checks |
| Semantic retrieval | Embedding adapter and vector-index integration | Offline/mocked tests; no live-model quality claim |
| Hybrid retrieval | Keyword, semantic, and combined retrieval paths | Offline tests; live comparative quality not measured |
| Answer generation | OpenAI SDK adapter and evidence-gating logic | Mocked responses only; no live generation claim |
| Local interfaces | FastAPI service and Streamlit demonstration UI | Local integration tests; no production deployment |
| Cost controls | SQLite reservation/settlement ledger and request restrictions | Offline budget and failure-path tests; not an account-wide spending cap |
| Safety boundaries | Fixed synthetic corpus, request allowlists, explicit no-match/error behavior | Offline tests; no production security certification |

## Architecture

```mermaid
flowchart TD
    U[Local user or test client] --> UI[Streamlit demo]
    U --> API[FastAPI interface]
    UI --> E[Retrieval and answer engine]
    API --> E
    E --> K[Keyword retrieval]
    E --> V[Semantic retrieval]
    D[Five synthetic documents] --> L[Validated loader and chunker]
    L --> K
    L --> IDX[ChromaDB vector index]
    IDX --> V
    EMB[Embedding provider adapter] --> IDX
    EMB --> V
    K --> F[Evidence selection and source checks]
    V --> F
    F --> G[Evidence-gated generation adapter]
    G --> R[Answer or explicit refusal with sources]
    B[SQLite budget ledger] -. request reservation and settlement .-> EMB
    B -. request reservation and settlement .-> G
```

The diagram describes implemented components and their intended relationships; it does **not** imply that the live OpenAI path or a production deployment was exercised.

## V0.1 — frozen offline baseline

The `v0.1.0-offline-baseline` tag preserves the standard-library-only keyword retrieval system. It accepts typed or JSON requests, validates a trusted local document root, extracts source coordinates, returns deterministic top-K hits, and distinguishes invalid input, loading problems, and no matches.

### Try the baseline without installing packages

From the repository root, start Python 3.13:

```sh
python -E -B -S -X utf8
```

Then run:

```python
import json
from pathlib import Path
from contract import search_json

root = Path.cwd() / "data" / "synthetic"
payload = json.dumps({"query": "recovery checklist", "top_k": 3})
response = json.loads(search_json(payload, root=root))
print(response["code"])
for hit in response["results"]:
    source = hit["source"]
    print(source["path"], source["chunk_id"], hit["score"])
    print(source["start_line"], source["end_line"])
```

The fixed [reference labels](tests/fixtures.py) expect `OK` and `it_incident.md` chunk `4` with score `2`. Try `退款进度` for a Chinese query or `satellite telemetry` for `NO_MATCH`.

### Reproduce V0.1 tests

```sh
python -E -B -S -X utf8 -m unittest discover -s tests -p "*.py" -v
python -E -B -S -X utf8 -m tests.benchmark
```

## V0.2 — semantic RAG extension

V0.2 adds `semantic_rag/` modules for embedding, ChromaDB indexing, semantic and hybrid retrieval, evidence-gated generation, local API/UI integration, and a bounded API-request ledger. The implementation uses fixed synthetic evaluation questions and source hashes to prevent accidental substitution of corpus material.

The live adapter is configured for `text-embedding-3-small` and `gpt-5.4-mini-2026-03-17`, but **neither model was called in the completed validation**. The real-model evaluation entry point exists solely for separately authorized integration work; running it requires credentials, approved outbound access, and paid-API authorization.

### Reproduce V0.2 offline tests

Use the project's already-provisioned Python 3.13 environment with its V0.2 dependencies installed. From the repository root:

```sh
python -E -B -X utf8 -m unittest discover -s tests_v02 -p "test_*.py" -q
```

For a Windows checkout with the existing `.venv-rag` environment, replace `python` with `.\.venv-rag\Scripts\python.exe` in PowerShell.

The V0.2 offline suite exercises mock transport behavior, budget safeguards, retrieval/service behavior, and a local Streamlit/FastAPI integration path. It does not measure actual hosted-model accuracy, billing, or availability. See [V0.2 results](docs/v0.2/RESULTS.md) for the recorded keyword-only evaluation and test boundaries.

## Testing and validation

| Evidence | Recorded result | Important qualification |
|---|---|---|
| V0.1 Windows 11 | 76 methods, zero failures/errors | 2 platform-related skips including subtests |
| V0.1 Linux x86-64 | 76 methods, zero failures/errors | 3 platform-related skips including subtests |
| V0.1 fixed-corpus Recall@3 | 100% on basic and expanded labeled positive groups | Synthetic, fixed labels only; not production recall |
| V0.1 no-match checks | 3/3 | Excluded from recall denominator |
| V0.2 Windows offline regression | 32/32 tests passed in two consecutive standard runs | Mocked model integration, not live OpenAI calls |
| V0.2 keyword holdout Recall@3 | 0.50 on four labeled positive holdout queries | No demonstrated real semantic improvement yet |
| Live OpenAI API evaluation | **Not executed** | No live generation, model-quality, or billing evidence |
| Production deployment | **Not executed** | No production reliability or latency claim |

The Windows V0.2 test history included an intermittent temporary ChromaDB SQLite file-lock cleanup error (`WinError 32`); subsequent full-suite runs passed twice. This is not represented as a proven permanent fix.

## Repository structure

```text
RAG_Lab/
├── data/synthetic/          # Five synthetic enterprise documents
├── semantic_rag/            # V0.2 retrieval, provider, API/UI, and budget modules
├── tests/                   # V0.1 tests, fixtures, and benchmark
├── tests_v02/               # V0.2 offline and integration tests
├── docs/                    # Baseline requirements, specification, and acceptance
│   └── v0.2/               # Extension requirements and test evidence
├── requirements/            # Dependency specifications
├── contract.py              # V0.1 JSON interface
├── service.py               # V0.1 retrieval service
├── loader.py                # V0.1 local document loading
├── chunking.py              # V0.1 source-preserving chunking
├── retrieval.py             # V0.1 keyword ranking
└── README.md
```

## Engineering scope and handoff

**Completed scope:** Application architecture, implementation of the local retrieval and integration components, fixed synthetic-data fixtures, automated regression testing, and engineering documentation.

**Outside completed scope:** Live OpenAI model integration testing, production credentials and quotas, real-world answer-quality validation, operational monitoring, formal independent third-party review, and production deployment. These are potential downstream integration activities, **not work claimed to have been completed by another team**.

The code is a **personal engineering demonstration**, not a claim of enterprise production usage. No real employer documents, customer records, or production logs are required.

## 中文介绍

本项目是用于 AI 应用工程师求职的企业知识助手工程作品集。V0.1 使用 Python 3.13 标准库实现可追溯的离线关键词检索；V0.2 扩展了向量索引、语义与混合检索、OpenAI SDK 适配、FastAPI、Streamlit 和预算保护机制。

**已完成的是代码实现与离线自动化验证**：V0.1 在 Windows 和 Linux 上各执行 76 个测试方法且无失败；V0.2 的 32 项离线测试连续两轮通过。真实 OpenAI API 调用、真实模型质量验收和生产部署均未执行，不作为本作品集的已完成成果。
