<div align="center">

<img src="docs/assets/hero.svg" alt="RegIntel: a new regulation comes in, a cited and reviewable impact assessment comes out" width="100%">

<br>

[![Live demo](https://img.shields.io/badge/Live_demo-regintel1.vercel.app-6366F1?style=for-the-badge&logo=vercel&logoColor=white)](https://regintel1.vercel.app)

[![CI](https://github.com/Niyati001/Enterprise-Conversational-RAG-Platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Niyati001/Enterprise-Conversational-RAG-Platform/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-green?style=flat-square)](LICENSE)

![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js_16-000000?style=for-the-badge&logo=nextdotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-336791?style=for-the-badge&logo=postgresql&logoColor=white)
![pgvector](https://img.shields.io/badge/pgvector-HNSW-6366F1?style=for-the-badge)
![Docker](https://img.shields.io/badge/Docker_Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)

**[Live demo](https://regintel1.vercel.app)** &nbsp;•&nbsp; **[The problem](#the-problem)** &nbsp;•&nbsp; **[What it does](#what-it-does)** &nbsp;•&nbsp; **[How it works](#how-it-works)** &nbsp;•&nbsp; **[Where it stands](#where-it-stands)** &nbsp;•&nbsp; **[Quickstart](#quickstart)**

</div>

<br>

> [!NOTE]
> **Working prototype, built in the open.** The retrieval backend, the citation validator and the review workbench are real and tested. There is no authentication yet, and no quality metrics have been recorded yet. [Where it stands](#where-it-stands) lists exactly what is done and what is not.

<br>

<div align="center">

<img src="docs/assets/demo.gif" alt="Screen recording of the live app: switching from Tenant A, which has two regulatory changes, to Tenant B, which has none, and back" width="92%">

<sub>The live app. Switching tenant changes which regulatory changes you can see.</sub>

</div>

---

## The problem

When a regulator amends a rule, a compliance team has to answer four questions, usually by hand and across scattered documents:

1. **What actually changed?**
2. **Which of our internal policies does it touch?**
3. **Who needs to act, and who signs off?**
4. **Can we prove all of that later?**

RegIntel is a prototype of that workflow for **RBI KYC directions** and NBFC compliance teams. The system does the reading, comparing and linking. A person makes every decision.

<div align="center">
<img src="docs/assets/workflow.svg" alt="Workflow: new circular, clause diff, impact mapping, human review, audit trail" width="100%">
</div>

---

## What it does

<table>
<tr>
<td width="62%">
<img src="docs/assets/screenshots/impact-review.png" alt="Impact Review workbench with a queue of amendments, a clause list with confidence levels, and an audit timeline">
</td>
<td width="38%" valign="top">

### Review a regulatory change

A three-pane workbench: the queue of amendments, the clauses each one changes, and the policy impacts with a confidence level on every item.

A reviewer **confirms or dismisses** each impact, and every action lands in an audit timeline with the document versions it was based on.

<sub>Screenshot: the built-in demo dataset based on the RBI KYC Master Direction.</sub>

</td>
</tr>
</table>

### Tenants stay separate

Every query is scoped to a tenant. Switch the tenant selector and the regulatory changes, search results and answers switch with it.

<img src="docs/assets/screenshots/tenant-isolation.png" alt="Side by side comparison: Tenant A shows two regulatory changes, Tenant B shows none" width="100%">

### Fabricated citations get caught

An answer is only as trustworthy as its sources. A citation validator checks the citations in an answer against the sources that were actually retrieved, and reports how many are valid. The test suite covers answers where every citation is valid, answers that mix valid and hallucinated citations, and answers with no citations at all.

<img src="docs/assets/screenshots/citation-tests.png" alt="Pytest output: three citation validator tests passing" width="82%">

### Ask the corpus and inspect retrieval

Ask in plain language and get a **streamed answer with numbered citations**. If nothing relevant is retrieved, the system says so instead of guessing. A search inspector runs the same query in **full-text, vector or hybrid** mode, so the retrieval layer can be compared, not just trusted.

---

## How it works

<div align="center">
<img src="docs/assets/architecture.svg" alt="Architecture: Next.js workbench, FastAPI backend, ingestion, retrieval and grounded answers, impact review, PostgreSQL with pgvector and S3-compatible storage" width="100%">
</div>

<br>

**Hybrid retrieval.** PostgreSQL full-text search (`tsvector` with a GIN index) and pgvector (HNSW, cosine, 384 dimensions) each produce a ranking. They are merged with Reciprocal Rank Fusion, which needs no weights to tune:

```
score(chunk) = sum over rankings of 1 / (60 + rank(chunk))
```

**Reliable ingestion.** Every upload is hashed with SHA-256 and deduplicated per tenant. The upload writes an outbox event in the same transaction, and a worker parses clauses, chunks the text and embeds it. Uploading the same file twice does not create a second copy.

**Grounded answers.** The prompt contains only retrieved, numbered chunks. The answer streams over server-sent events (`citations`, then `token`, then `done`).

**Tenant scoping.** Every query is filtered by tenant, and isolation is covered by tests in `tests/unit/test_rls_isolation.py`. <!-- TODO: if migrations enable Postgres row-level security and the app connects as a non-superuser role, say so here. -->

<details>
<summary><b>Code map generated from the repository</b></summary>
<br>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/code-map-dark.png">
  <img src="docs/assets/code-map-light.png" alt="Module level code map of the repository" width="100%">
</picture>

</details>

---

## Principles

| Principle | How it shows up |
|---|---|
| **A person decides** | Findings are proposals. A reviewer confirms or dismisses each one, and nothing declares an organisation compliant. |
| **Same input, same result** | Content hashing, per-tenant deduplication and an outbox keep ingestion repeatable. |
| **Tenants never mix** | Tenant-scoped queries on every read, with isolation tests in the suite. |
| **Check the sources** | A validator compares an answer's citations with what was retrieved. The answer path refuses when retrieval returns nothing. |
| **No invented numbers** | No accuracy or recall figure appears in this repository until it comes from a recorded evaluation run. |

---

## Where it stands

<div align="center">
<img src="docs/assets/roadmap.svg" alt="Roadmap: working now, next, later" width="100%">
</div>

<br>

| Area | State | Notes |
|---|---|---|
| Live deployment | ✅ Working | Frontend on Vercel at [regintel1.vercel.app](https://regintel1.vercel.app) |
| Upload, dedup, MinIO storage, outbox | ✅ Working | SHA-256 per tenant |
| Ingestion worker | ✅ Working locally | No retries or dead-letter queue yet |
| Hybrid search | ✅ Working | `fts`, `vector`, `hybrid` modes, RRF k=60 |
| Streaming grounded answers | ✅ Working | Refuses when nothing is retrieved |
| Citation validator | ✅ Built and unit tested | Reports a validity rate for an answer's citations <!-- TODO: confirm the validator runs inside /ask and /ask/stream, and say so here --> |
| Impact review backend | ✅ Working | Regulatory changes, clause diff, review actions, audit events |
| Impact Review UI | 🟡 Partly demo data | Reads changes from the API. The detailed diff and impact cards in the screenshot come from a built-in demo dataset. Changes created live so far have no clauses yet |
| Tenant isolation tests | ✅ Present | `tests/unit/test_rls_isolation.py` |
| Audit timeline per tenant | 🟡 Known issue | After switching tenant, the timeline still shows the previous tenant's entry |
| Authentication and roles | ⬜ Not built | `tenant_id` is currently a request parameter, so do not rely on the tenant selector as a security boundary |
| Real embeddings | ⬜ Not default | The `local` provider is a deterministic hash stub for CI. It is not semantic, so vector results with it are not meaningful |
| Live RBI amendment ingestion | ⬜ Not built | Clause diffs are seeded, not computed from real circulars |

> [!WARNING]
> Until authentication exists, treat the tenant selector as a demo control, not a security boundary.

---

## How it will be measured

Quality claims wait for evidence. The evaluation plan:

- **Retrieval:** labelled queries with Recall@k, MRR and NDCG@k, compared against full-text-only and vector-only baselines.
- **Citations:** structural validity (does the cited chunk exist, was it retrieved for this answer, is the user allowed to see it) reported separately from faithfulness of each claim, which is sampled and reviewed.
- **Regulatory impact:** a backtest on real historical RBI KYC amendments. The corpus is rebuilt as it stood before each amendment, expected impacts are labelled by hand before the system runs, and the sample size is reported with the result.

| Metric | Result |
|---|---|
| Retrieval Recall@k and MRR | Not yet measured |
| Citation validity on real answers | Not yet measured |
| Impact mapping precision and recall | Not yet measured |
| Cross-tenant leakage tests | Not yet measured |

This table fills in as runs are recorded. The full design is in [`PROJECT_SPEC.md`](PROJECT_SPEC.md).

---

## Quickstart

<details open>
<summary><b>Backend</b></summary>

```bash
# from the repository root: Postgres with pgvector, and MinIO
docker compose up -d

cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env              # then edit values

alembic upgrade head
uvicorn app.main:app --reload --port 8000
curl http://localhost:8000/health    # {"status":"ok"}
```

Run the ingestion worker in a second terminal:

```bash
python -m app.workers.ingest_worker
```

Key settings in `.env`:

```
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/regintel
MINIO_ENDPOINT=localhost:9000
EMBEDDING_PROVIDER=local     # CI stub, not semantic. Use a real provider for meaningful vector search
LLM_PROVIDER=local           # echo provider for tests
```

Checks:

```bash
pytest tests/ -v
ruff check app tests
mypy app tests
```

</details>

<details open>
<summary><b>Frontend</b></summary>

```bash
cd frontend
npm install
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local
npm run dev
```

Open http://localhost:3000. The app opens on **Impact Review**.

On Windows, if the project path contains `&`, run Next directly: `node node_modules\next\dist\bin\next dev`.

</details>

<details>
<summary><b>API reference</b></summary>

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `GET` | `/search` | Params: `tenant_id`, `q`, `limit`, `offset`, `doc_type`, `version_id`, `mode` (`fts`, `vector`, `hybrid`) |
| `POST` | `/ask` | Grounded answer with `citations[]` and `insufficient_evidence` |
| `POST` | `/ask/stream` | Same, streamed as `citations`, `token`, `done` or `error` events |
| `POST` | `/documents/upload` | Multipart: `tenant_id`, `title`, `doc_type`, `file`. Returns `version_id`, `content_hash`, `deduplicated`, `status` |

<!-- TODO: add the impact review endpoints from backend/app/impact/router.py -->

Interactive docs are served at `/docs` when the API is running.

</details>

---

## Decisions and trade-offs

| Decision | Reasoning |
|---|---|
| Reciprocal Rank Fusion over a weighted score sum | No weight to tune, and it holds up when lexical and vector scores sit on different scales |
| PostgreSQL with pgvector instead of a separate vector database | One store for relational data, full-text and vectors, which also makes tenant filtering a SQL concern. Index performance has not been benchmarked here yet |
| Full-text search described as lexical search, not BM25 | Postgres ranks differently from BM25, so the claim stays accurate |
| Server-sent events instead of WebSockets | A one-way token stream works through ordinary proxies |
| Deterministic hash embeddings for CI | Tests run without API keys and are reproducible. They say nothing about search quality |
| Impact Review as the default screen | Compliance work is review, confirm, record. It is not ask and answer |
| Modular monolith, not microservices | One deployable unit is the right size for this stage |

Architecture decision records live in [`docs/adr`](docs/adr).

---

<details>
<summary><b>Project layout</b></summary>

```
backend/
  app/
    core/         config, database sessions, object storage
    documents/    upload, parser, models
    search/       full-text, vector, RRF, embeddings, router
    rag/          LLM provider interface, ask and stream, citation validator
    impact/       regulatory changes, findings, clause diff, review, audit events
    workers/      ingestion worker
  migrations/     Alembic
  tests/
frontend/
  src/
    app/          Next.js app router
    components/   Impact Review, Chat, Search, evidence drawer, UI kit
    hooks/        health check, hydration-safe localStorage
    lib/          API client (SSE parser), types, demo seed data
docs/
  adr/            architecture decision records
  assets/         README images
.github/workflows/
```

</details>

---

<div align="center">

**Work in compliance or regulatory operations?** I'd value 15 minutes of your view on how circulars are handled today. Open an issue or reach out through my [GitHub profile](https://github.com/Niyati001).

Built by **Niyati Gupta** &nbsp;•&nbsp; MIT licensed

</div>
