# RAG_Lab — Portfolio Engineering Acceptance & Handoff

**Report date:** 2026-12-27
**Project:** Enterprise RAG Knowledge Assistant
**Purpose:** Personal AI Application Engineer portfolio demonstration
**Assessment:** Development and offline validation evidence reviewed; **not** a production acceptance or live-model certification.

## 1. Scope and version boundaries

| Scope | Recorded outcome | Evidence / boundary |
|---|---|---|
| V0.1 offline keyword baseline | Project-owner accepted; frozen tag `v0.1.0-offline-baseline` reported in Git history | `docs/FINAL_ACCEPTANCE_REPORT.md`, `docs/TASKS.md`; no production approval |
| V0.2 semantic RAG extension | Implementation and offline/mocked tests completed locally; final portfolio handoff under preparation | `semantic_rag/`, `tests_v02/`, `docs/v0.2/RESULTS.md` |
| Live OpenAI API validation | **NOT EXECUTED** | No real hosted-model performance, account access, usage, or billing evidence |
| Production deployment | **NOT EXECUTED** | No operational, security certification, SLA, or production performance claims |
| Formal independent review | **NOT COMPLETED** | AI-assisted and project-owner reviews are not independent third-party certification |

## 2. Delivered engineering capabilities

**V0.1:** Python 3.13 standard-library-only offline document loading, Unicode-aware chunking, deterministic literal ranking, typed/JSON request handling, source paths, chunk IDs, character/line ranges, explicit failure statuses, and local synthetic corpus.

**V0.2:** Embedding provider interface and OpenAI SDK adapter, ChromaDB indexing, keyword/semantic/hybrid retrieval paths, evidence-gated answer flow, FastAPI and Streamlit local interfaces, fixed synthetic input allowlists, and SQLite budget reservation/settlement safeguards. Live-provider behavior is **implemented but not exercised against the real API**.

## 3. Recorded verification

| Verification | Observed result | Important qualification |
|---|---|---|
| V0.1 Windows 11 | 76 discovered methods, 0 failures/errors | 2 platform-related skips including subtests |
| V0.1 Linux x86-64 | 76 discovered methods, 0 failures/errors | 3 platform-related skips including subtests |
| V0.1 basic/expanded macro Recall@3 | 100% / 100% on fixed positive labels | Synthetic fixed corpus only; not generalization evidence |
| V0.2 Windows offline full suite | 32/32 methods passed in two consecutive standard runs; exit code 0 both | Local/mock tests, not live OpenAI calls |
| V0.2 keyword formal group | Recall@3 1.00, MRR@3 1.00 (12 positive queries); no-match 2/2 | Keyword-only recorded evaluation |
| V0.2 keyword holdout group | Recall@3 0.50, MRR@3 0.50 (4 positive queries); no-match 2/2 | Two Chinese paraphrases were not retrieved by keyword baseline |
| API transport, usage, budget | Offline mock-based tests passed | Simulated token usage and charges, not account invoices |
| Local API/UI integration | Offline test path passed | Not browser visual acceptance or deployed service validation |

**Known issue history:** Windows temporary ChromaDB SQLite cleanup intermittently raised `WinError 32` in earlier test runs. Two subsequent complete regressions passed. Root cause and permanent elimination have **not** been established.

## 4. Safety and publication boundaries

- Use only the five pinned synthetic documents and test fixtures. Do not publish employer-owned source code or real customer/production data.
- Do not publish credentials, `.env` files, logs, temporary databases, local virtual environments, or machine-specific secrets.
- `.gitignore` is a preventive filter, **not** a complete audit: review tracked files, Git history, and staged diff before any public push.
- The V0.2 changes are currently reported as local modifications/untracked files; this report does **not** authorize commits, merges, pushes, deployment, dependency installation, or API calls.
- The README `requirements/` description should be verified: no direct regular files were observed in the previous non-recursive listing.
- `docs/v0.2/RESULTS.md` has a stale credential-availability statement from an earlier check. Update only with explicit document-edit approval, without displaying or copying the credential.

## 5. Handoff checklist

- [x] V0.1 acceptance evidence preserved.
- [x] V0.2 offline test evidence recorded.
- [x] Portfolio README revised locally; formatting check returned no findings.
- [ ] Verify README architecture, links, dependency instructions, and repository tree against actual files.
- [ ] Correct stale statements in the V0.2 results document under separate authorization.
- [ ] Complete repository and history secret/data/license/ownership review.
- [ ] Obtain explicit authorization for Git commit/push and public repository visibility.
- [ ] Capture a representative local demo screenshot, clearly labeled as offline/mock where applicable (optional).

## 6. Decision

**Portfolio documentation status: DRAFT — pending final owner review and public-release safety gate.**

The available evidence supports presenting this project as **AI application development plus offline validation**, not as a live OpenAI-validated or production-deployed enterprise system. No work is claimed to have been performed by an external integration or DevOps team.

**Evidence references:** `README.md`; `docs/FINAL_ACCEPTANCE_REPORT.md`; `docs/v0.2/PRD.md`; `docs/v0.2/RESULTS.md`; `tests_v02/`; `AGENTS.md`.
