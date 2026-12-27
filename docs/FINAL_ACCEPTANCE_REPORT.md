# Final acceptance | 离线关键词检索基线最终验收

**2026-12-27 · v0.1.0-offline-baseline · Personal job portfolio**

The project owner accepted D01–D10. This report consolidates the [D10 run and earlier evidence](TASKS.md). Archiving did not trigger another test run. The version is a proposed archive label. No repository or tag was created.

| Decision | Status |
|---|---|
| D01–D10 offline keyword baseline | PASSED |
| Project owner final acceptance | APPROVED |
| AI-assisted engineering review | COMPLETED |
| Formal independent review by a non-implementer | NOT_COMPLETED |
| Production deployment | NOT APPROVED |

## Scope and evidence

| Trace | Accepted behavior |
|---|---|
| FR-01, FR-05 · T01–T03, T12 | Trusted directory, recursive TXT and Markdown loading, BOM, file diagnostics, path and inert-content checks |
| FR-02, FR-04 · T04–T05 | Unicode windows, no overlap, original offsets and lines |
| FR-03, FR-04 · T06–T08, T14 | Literal scoring, top K, deterministic ties and chunk boundaries |
| FR-01–FR-05 · T09–T11, T13 | Typed and JSON requests, validation before reads, error priority, no-match and source fields |

All 14 acceptance scenarios and the first three [PRD](PRD.md) examples have passing evidence. NFR-01–NFR-06 cover offline execution, repeatability, traceability, data boundaries, partial failures and measured quality. The [specification](SPEC.md) and [plan](PLAN.md) define the scope. D09 closed M01–M03 and L01–L02. Eight public interfaces were verified.

## D10 final regression

| Standard discovery | Windows 11 | Linux x86-64 |
|---|---:|---:|
| Python | 3.13.14 | 3.13.18 |
| Methods | 76 | 76 |
| Failures / errors | 0 / 0 | 0 / 0 |
| Skips including subtests | 2 | 3 |
| Wall time | 0.464 s | 0.163 s |
| Exit code | 0 | 0 |

The cold-start T12 case originally failed on both systems when a patched execution guard intercepted Python loading its UTF-8 BOM codec. The authorized test-only fix loads the codec before interception. Both standalone cold starts passed. T12-first, plan-order and full discovery runs each collected 76 methods per platform with no failures or errors.

Windows skipped external and dangling symlinks due to privileges. Linux verified both and skipped the root and child junction cases and Windows path syntax, covered on Windows. Both verified hard links. Skips were never counted as passes. Linux used an existing Python 3.13 slim image with network disabled, a read-only mount and a temporary working copy.

## Retrieval evidence

The fixed labels in [fixtures.py](../tests/fixtures.py) cover four basic queries and fourteen expanded queries over the D01 synthetic data. For each query with relevant chunks, divide the number of distinct relevant source IDs retrieved in the first three hits by the number of distinct relevant IDs. Average per query within each group. Source IDs combine file path and chunk ID.

| Metric per platform | Windows | Linux |
|---|---:|---:|
| Basic macro Recall@3 (3 positive queries) | 100% | 100% |
| Expanded macro Recall@3 (12 positive queries) | 100% | 100% |
| NO_MATCH, excluded from recall | 3/3 | 3/3 |
| Stability and source verification | 18/18 | 18/18 |
| Fabricated sources observed | 0 | 0 |
| Timed calls | 90 | 90 |
| Range of query medians | 0.8011–2.2881 ms | 0.1625–0.8612 ms |

[Benchmark](../tests/benchmark.py) settings were K=3, 500 characters, zero overlap, one warm-up and five samples per query. Timing covered search_json including loading and serialization. Parsing the returned JSON and checking source text, offsets, lines and strict integer scores occurred outside timing. Both benchmark exits were zero. See [reproduction commands](../README.md#reproduce-the-evaluation).

## Integrity and limits

The following SHA-256 values identify the accepted implementation, fixtures, tests and corpus. Preserve original bytes and line endings when preparing a repository.

```text
dbf23e2d577d98cb3e1ce2377809c41f4bf1bc9d0a845c29ebb9cc3f0c9779d3  chunking.py
118c0106da37f9388c580aab0022c16f5ed8a9742f2109932f5b99eadccb551b  contract.py
f8fbf1754d25d68c1d18bd20a6cc9f9dd1c82638ae3e7c8eab3e6050484656ac  data/synthetic/customer_service_faq.md
4d7f529ae1997acae9b0ef1048157aeb799353ed25596868ccc889721266b0ac  data/synthetic/data_security.md
a93dfc31535d57b990393b4eec704bf983e9186207da2d254de36ced675d75cd  data/synthetic/employee_onboarding.txt
261b84c0ed3e34d1b15596639ad7236ac5838bdc0e367a297875a3208b6968d2  data/synthetic/it_incident.md
ff6117aa667867203baa4399a0a3ba766811ca9d0e17222fb7a970dcaef39f5a  data/synthetic/order_reconciliation.txt
98a19b2e87963afcefb032d5f9d149e2ddd0059d122ca602095b51247bcd2563  loader.py
9757af8009e7695530c22173929590c17fa7c0333a727e1f7ed04243b33654ef  models.py
b9a3667708bbe53f660f17ecb8da3681a428efdc0b28066536aa6b14554f1ed3  retrieval.py
99971aff05ac1bb82c622e5f7aa92ee384837e58f5acafb7f69c741d2e9f654b  service.py
56e29d7e5b0c13d9cfb084befa4261022905c1ec259fa95b78dda08a5f158729  tests/benchmark.py
5b78cb56318b10ccf1ee817c9a04248bb528bd6262401d1c39b98faaaaa09ff2  tests/fixtures.py
eb25a06ae812a5ca2d3ecaa3bb5a9a5a519705bff550f41f828fe36c5ea6087e  tests/test_chunking.py
8523a6a8bd91a0ddf06cb5082dee1bd51caf1906858f16afe4bd25b0be15682f  tests/test_d09.py
3f690120cccfe89f13d13da1b3b97a7508120516af76996be9022e9c378018fc  tests/test_d09_m03.py
4241e68d8ae36e062cb6cdbc2e55d377cda6e3d2c65d970fefc3631c95692872  tests/test_loader.py
7e5c016c88e6db4a16137f6634e1c7e4f6f18da24a18c2a3a9135e310dc15ec8  tests/test_paths.py
a65610344b60c82a562e2b485e35c050514a638e796b8ad4bf9b0811735a58ba  tests/test_request.py
c707ad150512db1014e8d1218b991b7c7932b09261d3dbe13c6172111a31fd39  tests/test_retrieval.py
cabb6c1a9f7ca8d62b7128494187e633ad2bd491e35626a7b5c911e8d9f41f12  tests/test_search.py
```

The five local documents are synthetic examples designated by D01-CR-001. The scores apply only to this fixed set. Generalization, production performance and adversarial concurrent filesystem changes remain unverified. No production threshold was defined.

项目负责人已正式验收 D01–D10 个人求职作品集版本。历史失败、冻结例外、原始性能记录及缺陷关闭证据保存在任务日志中。正式非实现者独立评审未完成，生产部署未获批准。封存不包含远程上传或后续功能授权。
