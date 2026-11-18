import logging
from fastapi import APIRouter, Request
from app.schemas.location import ApproximateLocationResponse
from app.services.location_service import fetch_ip_geolocation

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/location", tags=["Location"])


@router.get("/approximate", response_model=ApproximateLocationResponse)
def get_approximate_location(request: Request) -> ApproximateLocationResponse:
    """
    Returns non-sensitive approximate city/region/country based on client IP.
    Uses free-tier IP geolocation service with defensive timeouts and fallbacks.
    Never persists raw user IPs or requires browser GPS.
    """
    client_ip = None
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        client_ip = forwarded.split(",")[0].strip()
    elif request.client:
        client_ip = request.client.host

    return fetch_ip_geolocation(client_ip)
