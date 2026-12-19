import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.documents import router as documents_router
from app.api.routes.impact import router as impact_router
from app.api.routes.rag import router as rag_router
from app.api.routes.search import router as search_router

app = FastAPI(
    title="RegIntel API",
    root_path="/api",
)

cors_origins_env = os.getenv("CORS_ORIGINS", "")
allow_origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    *[origin.strip() for origin in cors_origins_env.split(",") if origin.strip()],
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents_router, prefix="/api")
app.include_router(search_router, prefix="/api")
app.include_router(rag_router, prefix="/api")
app.include_router(impact_router, prefix="/api")


@app.get("/health")
@app.get("/api/health")
def health_check():
    return {"status": "ok"}



