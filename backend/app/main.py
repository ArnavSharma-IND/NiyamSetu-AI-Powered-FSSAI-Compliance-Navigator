"""NiyamSetu FastAPI entrypoint (Phase 1 foundation)."""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

APP_VERSION = "0.1.0"

app = FastAPI(
    title="NiyamSetu API",
    description="FSSAI registration/licence readiness guidance (no government submission).",
    version=APP_VERSION,
)

raw_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.get("/health")
def health() -> dict[str, str]:
    """Return service health metadata for readiness checks."""
    return {
        "status": "ok",
        "service": "niyamsetu-api",
        "version": APP_VERSION,
    }
