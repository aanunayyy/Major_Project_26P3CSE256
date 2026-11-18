from app.routers.health import router as health_router
from app.routers.crops import router as crops_router
from app.routers.markets import router as markets_router
from app.routers.market_comparison import router as market_comparison_router
from app.routers.prices import router as prices_router
from app.routers.insights import router as insights_router
from app.routers.forecasts import router as forecasts_router
from app.routers.models import router as models_router
from app.routers.admin import router as admin_router
from app.routers.assistant import router as assistant_router
from app.routers.location import router as location_router

__all__ = [
    "health_router",
    "crops_router",
    "markets_router",
    "market_comparison_router",
    "prices_router",
    "insights_router",
    "forecasts_router",
    "models_router",
    "admin_router",
    "assistant_router",
    "location_router",
]
