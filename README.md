# Enterprise RAG Knowledge Assistant

**Offline keyword retrieval with verifiable sources · Python 3.13 · Standard library only**

[中文介绍](#中文介绍) · [Acceptance report](docs/FINAL_ACCEPTANCE_REPORT.md) · [Specification](docs/SPEC.md) · [Test history](docs/TASKS.md)

This portfolio project implements the retrieval stage of a RAG system. Search five synthetic enterprise documents in English and Chinese, then verify each hit against its original file, line range and character offsets. The baseline returns ranked passages and explicit diagnostics. It does not generate answers.

**Stage** `v0.1.0-offline-baseline` · D01–D10 accepted for a personal portfolio · Production deployment **NOT APPROVED**

## Try a search

From the project root, start Python 3.13 with `python -E -B -S -X utf8` (use `python3.13` where appropriate). Paste the following into the interpreter. No package installation, credentials or model service is required.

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

The [reference labels](tests/fixtures.py) predict `OK` and `it_incident.md 4 2`. Both distinct terms occur in chunk 4. Try `退款进度` for a Chinese query or `satellite telemetry` for an empty result with `NO_MATCH`. A missing or unreadable corpus has a separate error code.

## How a request flows

```mermaid
flowchart TD
    A[JSON request] --> B[contract.py]
    B --> C[service.py]
    T[Typed request] --> C
    C --> D[loader.py]
    F[Local TXT and Markdown] --> D
    D --> E[chunking.py]
    E --> G[retrieval.py]
    C -->|Query terms| G
    G --> H[Ranked hits with sources]
    H --> I[SearchResponse]
    C -->|Status and issues| I
    I --> J[JSON serialization]
```

- **Input and access.** Validate requests before reading files. The trusted root is the absolute project path to `data/synthetic`. Use a regular local directory without symlink or junction ancestors. Links and document instructions are never followed as commands.
- **Source tracking.** Decode UTF-8 with optional BOM, preserve line endings and split into 500-character windows by default, with zero overlap. Character ranges are half-open and line ranges inclusive.
- **Ranking.** Split on whitespace, case-fold and deduplicate terms. Each distinct literal substring matched in a chunk earns one point. Positive hits sort by descending score, relative path and numeric chunk ID. Default K is 3.
- **Failure handling.** Keep readable documents alongside file-level issues. Distinguish invalid requests, an empty corpus, failed loading and a valid search with no matches.

## Reproduce the evaluation

Exit the interpreter and run both commands from the project root. The explicit discovery pattern includes the tests in `benchmark.py`.

```sh
python -E -B -S -X utf8 -m unittest discover -s tests -p "*.py" -v
python -E -B -S -X utf8 -m tests.benchmark
```

| D10 evidence | Windows 11 | Linux x86-64 |
|---|---:|---:|
| Python | 3.13.14 | 3.13.18 |
| Methods discovered | 76 | 76 |
| Failures / errors | 0 / 0 | 0 / 0 |
| Platform skips including subtests | 2 | 3 |
| Macro Recall@3, basic / expanded | 100% / 100% | 100% / 100% |
| Expected no-match responses | 3/3 | 3/3 |
| Stable results and verified sources | 18/18 | 18/18 |
| Range of per-query median latency | 0.8011–2.2881 ms | 0.1625–0.8612 ms |

The fixed evaluation combines four fixture queries and fourteen corpus queries. Recall uses only the 15 queries with relevant chunks. Each platform recorded 90 timed JSON searches after one warm-up per query. See the [measurement boundaries and skip breakdown](docs/FINAL_ACCEPTANCE_REPORT.md).

## Engineering scope and limits

Requirements trace to T01–T14 through the [plan](docs/PLAN.md). The [task log](docs/TASKS.md) preserves failing tests, fixes, frozen hashes and the cold-start regression that exposed an interaction between a security test and Python's codec loader.

Literal matching can miss synonyms and phrases split across chunks. The corpus is small and static. Path checks do not provide an OS sandbox against concurrent file replacement. These measurements establish no production latency target or real-world recall guarantee. Embeddings, vector storage, LLM calls and a web UI are outside this baseline.

## 中文介绍

本项目是企业知识助手的离线关键词检索基线。只使用 Python 3.13 标准库和五份本地合成资料，返回可回查的原文片段、相对路径、块编号、字符坐标及行号。可直接运行上方示例，将查询替换为“退款进度”或“订单对账”。

D01–D10 已通过个人求职作品集级验收。两组固定标注集的宏平均 Recall@3 均为 100%，无匹配查询单独统计。Windows 与 Linux 互补验证了平台相关路径场景。已完成 AI 辅助工程复核及项目负责人验收，正式非实现者独立评审尚未完成，未批准生产部署。
