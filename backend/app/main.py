"""NiyamSetu FastAPI entrypoint (Phase 2: health + session/rule-engine routes)."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import db
from app.retrieval import seed_sources
from app.routes import router as sessions_router

APP_VERSION = "0.2.0"
logger = logging.getLogger("niyamsetu.app")

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    conn = db.connect_db()
    try:
        db.init_db(conn)
        seed_sources(conn)
    finally:
        conn.close()
    yield


app = FastAPI(
    title="NiyamSetu API",
    description="FSSAI registration/licence readiness guidance (no government submission).",
    version=APP_VERSION,
    lifespan=lifespan,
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


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled server exception (%s)", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error."},
    )


app.include_router(sessions_router)


@app.get("/health")
def health() -> dict[str, str]:
    """Return service health metadata for readiness checks."""
    return {
        "status": "ok",
        "service": "niyamsetu-api",
        "version": APP_VERSION,
    }
