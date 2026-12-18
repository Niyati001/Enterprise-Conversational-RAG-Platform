from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.documents.router import router as documents_router
from app.impact.router import router as impact_router
from app.rag.router import router as rag_router
from app.search.router import router as search_router

app = FastAPI(title="Enterprise Regulatory Intelligence")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents_router)
app.include_router(search_router)
app.include_router(rag_router)
app.include_router(impact_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}