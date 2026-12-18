# RegIntel — Enterprise Regulatory Intelligence Platform

**Regulatory Impact Review & Hybrid RAG Workbench for RBI KYC compliance — built for verifiable diffs, tenant-scoped retrieval, and human-in-the-loop audit trails.**

![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=flat-square&logo=fastapi)
![Next.js 16](https://img.shields.io/badge/Next.js%2016-000000?style=flat-square&logo=next.js)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql)
![pgvector](https://img.shields.io/badge/pgvector-FF6B35?style=flat-square)
![Tailwind](https://img.shields.io/badge/Tailwind-06B6D4?style=flat-square&logo=tailwindcss)
![Tests](https://img.shields.io/badge/Tests-21%20passing-brightgreen?style=flat-square)
![Ruff](https://img.shields.io/badge/Ruff-clean-brightgreen?style=flat-square)

![Impact Review Workspace](docs/impact-review.png)

---

## Why This Isn't Just Another RAG Chatbot

| Generic RAG Chatbot | RegIntel |
|---------------------|----------|
| Single answer + opaque citations | **Clause-level diffing** — side-by-side or unified view of old vs. amended regulatory text |
| No workflow for reviewing impacts | **Impact Review workbench** — Confirm/Dismiss each policy impact with rationale & confidence |
| No audit trail | **Human-in-the-loop Audit Timeline** — persisted to `localStorage`, timestamped, actor-attributed |
| Tenant isolation = query filter | **Tenant-scoped retrieval** — enforced at DB layer via `WHERE tenant_id = ...` on every query |

---

## Key Capabilities (Honest & Verified)

### Backend — FastAPI + PostgreSQL + pgvector

| Capability | Implementation |
|------------|----------------|
| **Hybrid Search** | PostgreSQL FTS (`tsvector` + GIN index) + `pgvector` HNSW cosine index (`vector(384)`) + **Reciprocal Rank Fusion (k=60)** |
| **Search Modes** | `fts` \| `vector` \| `hybrid` (default) via `GET /search?mode=...` |
| **Tenant Isolation** | Enforced on every query: `Chunk.tenant_id == tenant_id` + `DocumentVersion.status == 'READY'` |
| **Grounded RAG** | `POST /ask` / `POST /ask/stream` — retrieves top-K, builds numbered context, cites as `[1]`, `[2]` |
| **Insufficient Evidence** | Returns structured refusal (`insufficient_evidence: true`) when 0 chunks match |
| **SSE Streaming** | `event: citations` → `event: token` × N → `event: done` (or `event: error`) |
| **Document Ingestion** | `POST /documents/upload` — SHA-256 dedup, MinIO storage, outbox event for async clause/chunk worker |
| **Schema** | `documents`, `document_versions` (unique `tenant_id+content_hash`), `clauses`, `chunks` (FTS `search_vector`, `embedding vector(384)`), `outbox_events`, `jobs` |

### Frontend — Next.js 16 (App Router) + TypeScript + Tailwind + Framer Motion

| View | Description |
|------|-------------|
| **Impact Review** (default) | 3-pane workbench: **Left** — Regulatory Changes queue (RBI KYC demo seed data) • **Center** — Clause diff (Side-by-Side / Unified toggle) with expandable policy impact cards (Confirm/Dismiss, confidence pills, Evidence toggle showing "Checked against retrieved source") • **Right** — Audit Timeline (chronological, actor, action, version refs) |
| **Ask** | SSE streaming chat with inline citation pills `[1]`, `[2]` that highlight Evidence Drawer cards on click |
| **Search** | Chunk inspector with mode selector (Hybrid/FTS/Vector), doc-type filter, limit, expandable results with scores |

> **Data honesty**: The Impact Review RBI KYC dataset (`frontend/src/lib/demo-impact-data.ts`) is **demo seed data** — 3 amendments, 7 clauses, 9 policy impacts, 10 audit entries. Replace with live diff-ingestion pipeline when available.

---

## Architecture

```mermaid
flowchart LR
    A[POST /documents/upload] --> B[SHA-256 Dedup + MinIO]
    B --> C[Outbox Event: document.uploaded]
    C --> D[Ingest Worker]
    D --> E[Clause Parsing]
    D --> F[Chunking + Token Count]
    D --> G[Local Embeddings (SHAKE-256, 384-dim)]
    E --> H[(PostgreSQL)]
    F --> H
    G --> H
    H --> I[FTS: tsvector + GIN]
    H --> J[Vector: pgvector HNSW ivfflat]
    I --> K[GET /search?mode=hybrid]
    J --> K
    K --> L[Reciprocal Rank Fusion k=60]
    L --> M[POST /ask → Grounded Prompt]
    L --> N[POST /ask/stream → SSE]
    M --> O[Answer + Citations]
    N --> O
    O --> P[Impact Review UI: Diff + Policy Cards + Audit Timeline]
```

---

## Quickstart

### Backend (FastAPI)

```bash
cd backend

# 1. Create venv & install
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Configure env (.env)
# DATABASE_URL=postgresql://user:pass@localhost:5432/regintel
# MINIO_ENDPOINT=localhost:9000
# MINIO_ACCESS_KEY=...
# MINIO_SECRET_KEY=...
# EMBEDDING_PROVIDER=local   # deterministic SHAKE-256 for CI
# LLM_PROVIDER=local         # echo provider for CI

# 3. Start Postgres + pgvector (Docker)
docker run -d --name pgvector \
  -e POSTGRES_DB=regintel -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres \
  -p 5432:5432 pgvector/pgvector:pg16

# 4. Run migrations
alembic upgrade head

# 5. Start API
uvicorn app.main:app --reload --port 8000

# 6. Verify
curl http://localhost:8000/health
# {"status":"ok"}

# 7. Tests & Lint
pytest tests/ -v        # 21 tests
ruff check app tests    # clean
```

### Frontend (Next.js 16)

```bash
cd frontend

# 1. Install
npm install

# 2. Configure env (.env.local)
# NEXT_PUBLIC_API_URL=http://localhost:8000

# 3. Dev server
npm run dev
# Windows path has "&" → use direct node:
# node node_modules\next\dist\bin\next dev

# 4. Production build
node node_modules\next\dist\bin\next build
```

Open **http://localhost:3000** — lands on **Impact Review** by default.

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check → `{"status":"ok"}` |
| `GET` | `/search` | Hybrid search. Params: `tenant_id` (UUID), `q` (str), `limit` (1-50), `offset`, `doc_type`, `version_id`, `mode` (fts\|vector\|hybrid) |
| `POST` | `/ask` | Grounded RAG (non-streaming). Body: `AskRequest` → `AskResponse` (`answer`, `citations[]`, `insufficient_evidence`) |
| `POST` | `/ask/stream` | SSE streaming RAG. Body: `AskRequest` + `stream:true`. Events: `citations`, `token`, `done`, `error` |
| `POST` | `/documents/upload` | Multipart: `tenant_id`, `title`, `doc_type`, `file`. Returns `version_id`, `document_id`, `content_hash`, `deduplicated`, `status` |

**Search Response (`SearchResponse`)**:
```json
{
  "results": [{ "chunk_id", "version_id", "document_id", "title", "doc_type", "clause_path", "snippet", "score", "text" }],
  "total": 0,
  "limit": 10,
  "offset": 0
}
```

**Ask Request (`AskRequest`)**:
```json
{
  "tenant_id": "uuid",
  "question": "str",
  "limit": 5,
  "mode": "hybrid",
  "doc_type": "regulation",
  "version_id": "uuid|null",
  "stream": false
}
```

---

## Engineering Decisions & Trade-offs

| Decision | Rationale |
|----------|-----------|
| **RRF (k=60) over weighted sum** | Parameter-free, robust to score distribution shifts; avoids tuning `alpha` per domain |
| **PostgreSQL + pgvector over dedicated vector DB** | Single operational surface, ACID + FTS + vector in one engine, HNSW index performs well at <1M vectors; saves infra cost |
| **SSE over WebSockets** | Simpler infra (works through any proxy/LB), auto-reconnect via `EventSource`, unidirectional fits RAG token stream |
| **Refuse on `insufficient_evidence`** | Prevents hallucination; forces retrieval improvement rather than masking gaps |
| **Deterministic local embeddings (SHAKE-256)** | CI/CD runs without API keys; identical vectors for identical text — reproducible tests |
| **Impact Review > Chat UI** | Compliance workflows are *review → confirm → audit*, not *ask → answer*; diff + policy cards + timeline match the mental model |

---

## Current Limitations & Roadmap

| Area | Status | Next Steps |
|------|--------|------------|
| **Live RBI circular scraper / diff pipeline** | ❌ Not built | Scrape `rbi.org.in` → parse PDF → clause-level diff → auto-seed Impact Review |
| **Cross-tenant adversarial test suite** | ❌ Not built | Parametrized tests asserting zero leakage across `tenant_id` boundaries |
| **LLM provider eval harness** | ❌ Not built | Swap `local` → `openai`/`anthropic`/`ollama`; benchmark groundedness vs. latency |
| **Persistent DB-backed audit trail** | ⚠️ `localStorage` only | Add `audit_events` table + API; replace `localStorage` with server-persisted log |
| **Auth / RBAC** | ❌ Not built | JWT + role-based access (Analyst, Reviewer, Compliance Officer) |
| **Ingestion worker deployment** | ⚠️ Local only | Package as container; add dead-letter queue, retries, observability |
| **Cross-reference resolution** | ❌ Not built | Link `§ 16(a)` → `§ 18` internal refs in diff view |

---

## Project Structure

```
enterprise-regulatory-intelligence/
├── backend/
│   ├── app/
│   │   ├── core/           # config, db, storage
│   │   ├── documents/      # upload, parser, models (Document, Version, Clause, Chunk, Outbox, Job)
│   │   ├── search/         # FTS + Vector + RRF service, router, embeddings
│   │   ├── rag/            # LLM provider abstraction, grounded ask/stream
│   │   └── workers/        # ingest_worker (clause parse, chunk, embed, outbox)
│   ├── migrations/         # Alembic: GIN on search_vector, HNSW on embedding
│   └── tests/              # 21 unit tests (search, rag, health, tenant isolation)
└── frontend/
    ├── src/
    │   ├── app/            # Next.js App Router (page.tsx, layout.tsx, globals.css)
    │   ├── components/     # ImpactReviewView, ChatView, SearchView, Sidebar, TopBar, EvidenceDrawer, UI kit
    │   ├── hooks/          # useHealth, useLocalStorage (hydration-safe)
    │   ├── lib/            # api.ts (SSE parser), types.ts, demo-impact-data.ts, utils.tsx
    │   └── components/ui/  # Button, Input, Select, Badge, Card, ScrollArea, SegmentedControl
    └── package.json
```

---

## License

MIT — build something real.