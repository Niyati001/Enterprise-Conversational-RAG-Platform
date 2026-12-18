from fastapi import FastAPI

app = FastAPI(title="Enterprise Regulatory Intelligence")


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}
