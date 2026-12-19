# RegIntel — Enterprise Regulatory Intelligence & Conversational RAG Platform

**Multi-tenant regulatory change intelligence with auditable impact analysis, hybrid retrieval, and conversational RAG — built for compliance teams.**

---

## Hero Pitch

RegIntel solves the core problem of **regulatory change management at enterprise scale**: when a regulation amends (e.g., Basel III, GDPR, KYC/AML rules), compliance teams must rapidly identify which internal policies are affected, assess impact, document review decisions, and maintain a full audit trail — all while enforcing strict tenant isolation.

**What RegIntel delivers:**

| Capability | Description |
|------------|-------------|
| **Regulatory Change Ingestion** | Upload amended regulations; extract clause-level changes (old vs. new text) with version tracking |
| **Automated Impact Analysis** | Hybrid search (FTS + pgvector + RRF) matches regulatory clauses against internal policy corpus; produces findings with confidence scores |
| **Review Workspace** | Side-by-side / unified diff viewer; confirm/dismiss findings with audit trail; filter by status, confidence, regulation |
| **Audit Timeline** | Immutable event log (confirm, dismiss, diff-generated, analysis-started/failed) with actor, timestamp, before/after context |
| **Conversational RAG** | Sync + streaming (SSE) endpoints for grounded Q&A over tenant-scoped documents with citations |
| **Multi-Tenant Isolation** | PostgreSQL Row-Level Security (RLS) enforced at DB level; `app.current_tenant_id` GUC via `set_config()`; fail-closed by default |

---

## Architecture

```mermaid
flowchart TB
    subgraph FE[Frontend — Next.js 14 / React 18 / Vercel]
        UI[Impact Review UI<br/>Search & RAG Chat<br/>Admin Dashboard]
    end

    subgraph BE[Backend — FastAPI / Python 3.11 / Vercel]
        API[FastAPI App<br/>/api prefix + root]
        DOC[Documents<br/>Upload / Dedupe / Outbox]
        SRCH[Search<br/>FTS / Vector / Hybrid]
        RAG[RAG Ask<br/>Sync + Streaming SSE]
        IMP[Impact<br/>Changes / Findings / Audit / Diff]
    end

    subgraph DB[Neon PostgreSQL 16 + pgvector 0.7]
        RLS[(RLS Policies<br/>tenant_id = current_setting)]
        VEC[HNSW Indexes<br/>cosine similarity]
        FTS[GIN Indexes<br/>tsvector / websearch_to_tsquery]
        TABLES[regulatory_changes<br/>impact_findings<br/>audit_events<br/>documents/versions/chunks<br/>clauses]
    end

    subgraph ING[Ingest Worker — Background / Serverless]
        EXT[Text Extraction<br/>pdfminer / marker]
        CHNK[Semantic Chunking<br/>clause-aware]
        EMB[Deterministic Embeddings<br/>SHAKE-256 / local model]
        IDX[Index Refresh<br/>pgvector + tsvector]
    end

    subgraph STORE[Object Storage — MinIO / S3]
        OBJ[(Raw Documents<br/>Versioned by content hash)]
    end

    UI -->|HTTPS| API
    API -->|SQLAlchemy sync| DB
    DOC --> OBJ
    ING --> OBJ
    ING --> DB
    SRCH -.->|RRF k=60| VEC
    SRCH -.->|ts_rank| FTS
```

**Key architectural decisions:**

- **Sync SQLAlchemy + FastAPI** — no async complexity; works on Vercel Python runtime
- **RLS at DB layer** — tenant isolation enforced even if app bugs; `FORCE ROW LEVEL SECURITY` on all tenant-scoped tables
- **Custom GUC `app.current_tenant_id`** — session-scoped via `set_config('app.current_tenant_id', tenant_id, false)`; policies read via `current_setting('app.current_tenant_id')::uuid`
- **Deterministic embeddings** — SHAKE-256 for CI/CD reproducibility; swap to hosted models (OpenAI, Cohere) via `EMBEDDING_PROVIDER`
- **Reciprocal Rank Fusion (RRF, k=60)** — combines FTS (`ts_rank_cd`) + vector (`embedding <=> query`) scores without weight tuning
- **Outbox pattern** — document upload emits `document.uploaded` event for async ingest worker

---

## Key Features

### 1. Multi-Tenant Isolation (PostgreSQL RLS)
- `ALTER TABLE ... ENABLE ROW LEVEL SECURITY; ALTER TABLE ... FORCE ROW LEVEL SECURITY;`
- Policies: `USING (tenant_id = current_setting('app.current_tenant_id')::uuid)` + `WITH CHECK` on INSERT/UPDATE
- **Adversarial test suite** (15 tests): cross-tenant SELECT/INSERT/UPDATE/JOIN isolation, fail-closed behavior, service-layer integration

### 2. Hybrid / FTS / Vector Search
| Mode | Implementation | Use Case |
|------|----------------|----------|
| `fts` | `websearch_to_tsquery` + `ts_rank_cd` + GIN index | Exact legal refs, phrase matching |
| `vector` | `pgvector` HNSW (`ivfflat` fallback) + cosine | Semantic paraphrase, concept search |
| `hybrid` | RRF (k=60) over both result sets | Default; best recall across query types |

### 3. Regulatory Change & Impact Review Workspace
- **Change registry**: `amendment_id` (unique per tenant), `version_from/to`, `effective_date`, affected clauses (JSON array)
- **Impact findings**: regulatory clause ↔ policy clause mapping with `rationale`, `confidence_score`, `status` (pending/confirmed/dismissed/partially-dismissed)
- **Clause diff**: Side-by-side + unified diff lines (`added`/`removed`/`unchanged`) with line numbers
- **Audit timeline**: Immutable events linked to change/finding; `actor_name`, `action`, `details`, `meta` (JSON)

### 4. RAG Q&A (Sync + Streaming)
- `POST /api/ask` → `AskResponse { answer, citations[], insufficient_evidence }`
- `POST /api/ask/stream` → SSE events: `citations`, `token` (streaming), `done`, `error`
- Grounded prompt with numbered context chunks; citations include `chunk_id`, `title`, `clause_path`, `snippet`, `score`
- `insufficient_evidence` flag when no chunks exceed threshold

---

## API Endpoints

All endpoints mounted at **`/api`** (Vercel) **and** root (local dev). `tenant_id` passed as query param (UUID) on all routes.

### Documents
| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/documents/upload` | Multipart upload; deduplicates by SHA-256 content hash; returns `version_id`, `document_id`, `deduplicated` bool |

### Search
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/search` | Hybrid/FTS/Vector search; params: `q`, `limit` (1-50), `offset`, `doc_type`, `version_id`, `mode` (fts\|vector\|hybrid) |

### RAG
| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/ask` | Sync grounded Q&A; body: `AskRequest { tenant_id, question, limit?, doc_type?, version_id?, mode?, stream:false }` |
| `POST` | `/api/ask/stream` | Streaming SSE; same body with `stream:true` |

### Impact — Regulatory Changes
| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/impact/changes` | Create change; body: `RegulatoryChangeCreate { amendment_id, version_from, version_to, effective_date, title, description?, source_url?, source_document_id?, affected_clauses[] }` |
| `GET` | `/api/impact/changes` | List with pagination; query: `status?`, `page`, `page_size` |
| `GET` | `/api/impact/changes/{change_id}` | Get single change with affected clauses |
| `PATCH` | `/api/impact/changes/{change_id}` | Update status, affected_clauses, error_message |

### Impact — Analysis
| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/impact/analyze` | Run impact analysis; body: `ImpactAnalyzeRequest { regulatory_change_id, search_mode, top_k, confidence_threshold, force_reanalyze }` |

### Impact — Findings
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/impact/findings` | List findings; filters: `regulatory_change_id?`, `status?`, `confidence?`, pagination |
| `GET` | `/api/impact/findings/{finding_id}` | Get single finding |
| `POST` | `/api/impact/findings/{finding_id}/review` | Confirm/dismiss; body: `ReviewActionRequest { action: confirm\|dismiss, review_notes?, actor_name? }` |
| `PATCH` | `/api/impact/findings/{finding_id}` | Update status / review_notes |

### Impact — Clause Diff
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/impact/changes/{change_id}/clauses/{clause_id}/diff` | Side-by-side / unified diff lines for a clause |

### Impact — Audit Events
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/impact/audit` | List audit events; filters: `regulatory_change_id?`, `impact_finding_id?`, pagination |
| `GET` | `/api/impact/audit/{event_id}` | Get single audit event |

### Health
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` / `/api/health` | `{ "status": "ok" }` |

---

## Local Setup

### Prerequisites
- Python 3.11+
- Node.js 20+ (for frontend)
- PostgreSQL 16 + pgvector (or Neon cloud)
- MinIO / S3-compatible storage
- Redis (optional, for caching)

### Backend
```bash
cd backend

# Create virtual env
python -m venv .venv && source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install deps
pip install -e ".[dev]"

# Configure environment
cp .env.example .env
# Edit .env — set DATABASE_URL (Neon) or POSTGRES_* components

# Run migrations (creates tables, RLS policies, indexes)
alembic upgrade head

# Start dev server
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
cp .env.example .env.local
# Set NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev
```

### Environment Variables (backend/.env)

| Variable | Required | Description |
|----------|----------|-------------|
| `DATABASE_URL` | Yes* | Full Neon/Postgres DSN: `postgresql+psycopg://user:pass@host:port/db?sslmode=require` |
| `POSTGRES_*` | If no DATABASE_URL | Individual components (db, user, pass, host, port) |
| `REDIS_HOST`, `REDIS_PORT` | No | Redis for caching |
| `MINIO_ENDPOINT`, `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD`, `MINIO_BUCKET` | Yes | S3-compatible storage |
| `EMBEDDING_DIM` | No | Default 384 (local model) |
| `EMBEDDING_PROVIDER` | No | `local` \| `openai` \| `cohere` |
| `LLM_PROVIDER` | No | `local` \| `openai` \| `anthropic` |
| `CORS_ORIGINS` | No | Comma-separated production origins (e.g., `https://app.example.com`) |

> `DATABASE_URL` takes precedence over `POSTGRES_*` components.

---

## Vercel Deployment

### Repository Structure
```
enterprise-regulatory-intelligence/
├── vercel.json          # Root config: routes /api/* → backend service
├── backend/
│   ├── vercel.json      # @vercel/python builder
│   └── ...
└── frontend/
    └── vercel.json      # Next.js config
```

### Deploy Steps
1. **Push to GitHub** (main branch)
2. **Import in Vercel** → select repo → **Monorepo** (root directory)
3. **Configure two services:**
   - **Frontend**: Framework = Next.js, Root = `frontend`
   - **Backend**: Framework = Other, Root = `backend`, Build Command = `pip install -e .`, Output = `app.main:app`
4. **Add Environment Variables** (Project Settings → Environment Variables):
   - `DATABASE_URL` (Neon connection string with `sslmode=require`)
   - `CORS_ORIGINS` = `https://your-frontend.vercel.app`
   - `MINIO_*` / `REDIS_*` / `EMBEDDING_*` / `LLM_*`
5. **Deploy** — Vercel builds both services; rewrites route `/api/*` to backend

### Vercel-Specific Notes
- **Python runtime**: `@vercel/python` uses `requirements.txt` or `pyproject.toml`; max 50MB bundle
- **Serverless functions**: 10s timeout (Hobby), 60s (Pro); long-running ingest should use background worker (separate service or cron)
- **Database connections**: Neon serverless scales to zero; use connection pooling (`pgbouncer` via Neon) for production
- **CORS**: Backend allows `https://regintel1*.vercel.app` via regex + `CORS_ORIGINS`

---

## Evaluation Harness

Retrieval quality measured on golden RBI KYC dataset (12 queries, 3 categories):

```bash
cd backend
python -m evals.eval_retrieval
```

| Mode | Recall@3 | Recall@5 | MRR | Avg Latency |
|------|----------|----------|-----|-------------|
| fts   | 8.33% | 8.33% | 0.083 | 8.9ms |
| vector | 0.00% | 0.00% | 0.000 | 66.7ms |
| hybrid | 8.33% | 8.33% | 0.083 | 64.4ms |

> Deterministic SHAKE-256 embeddings ensure reproducible CI/CD benchmarks.

---

## Screenshots (Placeholder)

| View | Description |
|------|-------------|
| **Impact Review Hero** | Split pane: regulatory change tree (left) → clause diff + findings table (right) |
| **Search/Hybrid View** | Query bar with mode toggle; results cards showing snippet, score, clause path, doc type |
| **RAG Ask View** | Chat interface with streaming tokens; citation panel expands on hover |

> Add PNG/GIF files to `docs/screenshots/` and reference here.

---

## Demo (30–45s)

| Format | Link |
|--------|------|
| GIF | `docs/demo/regintel-demo.gif` |
| MP4 | `docs/demo/regintel-demo.mp4` |

**Script:**
1. Upload amended regulation (PDF) → auto-extract clauses
2. Run impact analysis → findings appear with confidence badges
3. Open clause diff → side-by-side old vs. new
4. Confirm finding → audit event logged instantly
5. Ask RAG question → grounded answer with citations

---

## Testing & Quality Gates

```bash
# Backend
cd backend
python -m pytest tests/ -v          # 53 tests (RLS isolation, search, RAG, impact)
python -m ruff check app/           # Lint
python -m mypy app/                 # Type check (strict)

# Frontend
cd frontend
npm run lint
npm run typecheck
```

**CI Pipeline** (GitHub Actions):
- `mypy` (strict) → `ruff` → `pytest` → build frontend → deploy preview

---

## License

Proprietary — Internal Use Only.