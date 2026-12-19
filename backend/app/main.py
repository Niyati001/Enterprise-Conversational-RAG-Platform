import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="RegIntel API",
    root_path="/api",
)

# CORS setup (reads CORS_ORIGINS from Vercel env vars)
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

app.include_router(documents_router)
app.include_router(search_router)
app.include_router(rag_router)
app.include_router(impact_router)

@app.get("/health")
@app.get("/api/health")
def health_check():
    return {"status": "ok"}