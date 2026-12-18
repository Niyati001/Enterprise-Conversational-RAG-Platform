from fastapi import FastAPI

from app.documents.router import router as documents_router

app = FastAPI(title="Enterprise Regulatory Intelligence")
app.include_router(documents_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}