from fastapi import APIRouter
from app.core.config import settings
from app.schemas.health import HealthResponse

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", response_model=HealthResponse)
def get_health() -> HealthResponse:
    """Return backend health and configuration status."""
    db_type = "sqlite" if settings.DATABASE_URL.startswith("sqlite") else "postgresql"
    return HealthResponse(
        status="healthy",
        environment=settings.ENVIRONMENT,
        database=db_type,
        version="1.0.0",
        message="Smart Agri Market Intelligence Platform API is running.",
    )
