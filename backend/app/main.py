import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.documents.router import router as documents_router
from app.impact.router import router as impact_router
from app.rag.router import router as rag_router
from app.search.router import router as search_router

app = FastAPI(title="Enterprise Regulatory Intelligence")

# CORS origins - includes local dev and Vercel production
allowed_origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
# Allow additional origins from environment variable (comma-separated)
extra_origins = os.getenv("CORS_ORIGINS", "")
if extra_origins:
    allowed_origins.extend([o.strip() for o in extra_origins.split(",") if o.strip()])

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=r"https://regintel1.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents_router)
app.include_router(search_router)
app.include_router(rag_router)
app.include_router(impact_router)

# Also expose under /api for Vercel routing
app.include_router(documents_router, prefix="/api")
app.include_router(search_router, prefix="/api")
app.include_router(rag_router, prefix="/api")
app.include_router(impact_router, prefix="/api")


@app.get("/health")
@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}

