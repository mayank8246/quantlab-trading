"""QUANTLAB API entrypoint. Run: uvicorn app.main:app --port 8001"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models  # noqa: F401  (register tables)
from app.api import academy, analytics, auth, backtests, dashboard, market_data, portfolio, reports, risk, strategies
from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.services import academy_service, market_data_service
from app.utils import errors

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    s.resolved_secret()  # fail fast in production without a secret
    if s.env != "production":
        Base.metadata.create_all(engine)  # production uses Alembic migrations
    if s.seed_sample_data:
        with SessionLocal() as db:
            market_data_service.ensure_sample_data(db)
    if s.seed_academy:
        with SessionLocal() as db:
            academy_service.seed(db)
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="QUANTLAB API", version="1.0.0", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json",
                  description="Quantitative trading research & backtesting platform. Educational and simulated: no real money, no investment advice.")
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_origin_list, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Content-Type"])
    errors.install(app)
    v1 = APIRouter(prefix="/api/v1")
    for r in (auth, dashboard, market_data, analytics, strategies, backtests, risk, portfolio, reports, academy):
        v1.include_router(r.router)
    app.include_router(v1)

    @app.get("/api/health", tags=["meta"])
    def health():
        return {"status": "ok"}

    return app


app = create_app()
