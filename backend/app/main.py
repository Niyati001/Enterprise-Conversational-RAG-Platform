from fastapi import FastAPI

from app.documents.router import router as documents_router
from app.search.router import router as search_router

app = FastAPI(title="Enterprise Regulatory Intelligence")
app.include_router(documents_router)
app.include_router(search_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}