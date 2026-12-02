import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.database.init_db import init_db
from app.routers import (
    health_router,
    crops_router,
    markets_router,
    market_comparison_router,
    prices_router,
    insights_router,
    forecasts_router,
    models_router,
    admin_router,
    assistant_router,
    location_router,
)

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager to handle startup and shutdown events."""
    logger.info("Starting up Smart Agri Market Intelligence API...")
    if os.getenv("TESTING") != "true":
        init_db()
    yield
    logger.info("Shutting down Smart Agri Market Intelligence API...")


app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "Agricultural Market Intelligence API designed to assist Indian farmers with "
        "transparent mandi prices, market comparison, forecasting readiness, net returns, "
        "opportunity scoring, and risk analysis."
    ),
    version="3.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
)

# Configure CORS restricted to configured frontend origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_origin_regex=settings.BACKEND_CORS_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["Root"])
def root_status():
    """Root endpoint verifying API operational status."""
    return {
        "platform": settings.PROJECT_NAME,
        "phase": "Phase 7 — Integrated Production & Demo-Ready Agricultural Intelligence Platform",
        "status": "online",
        "documentation": "/docs",
        "health_check": f"{settings.API_V1_STR}/health",
    }


# Include modular routers under API_V1_STR (/api)
app.include_router(health_router, prefix=settings.API_V1_STR)
app.include_router(crops_router, prefix=settings.API_V1_STR)
app.include_router(markets_router, prefix=settings.API_V1_STR)
app.include_router(market_comparison_router, prefix=settings.API_V1_STR)
app.include_router(prices_router, prefix=settings.API_V1_STR)
app.include_router(insights_router, prefix=settings.API_V1_STR)
app.include_router(forecasts_router, prefix=settings.API_V1_STR)
app.include_router(models_router, prefix=settings.API_V1_STR)
app.include_router(admin_router, prefix=settings.API_V1_STR)
app.include_router(assistant_router, prefix=settings.API_V1_STR)
app.include_router(location_router, prefix=settings.API_V1_STR)
