import logging
from typing import Optional
import httpx
from app.schemas.location import ApproximateLocationResponse

logger = logging.getLogger(__name__)

PRIVATE_IP_PREFIXES = (
    "127.",
    "10.",
    "192.168.",
    "172.16.",
    "172.17.",
    "172.18.",
    "172.19.",
    "172.20.",
    "172.21.",
    "172.22.",
    "172.23.",
    "172.24.",
    "172.25.",
    "172.26.",
    "172.27.",
    "172.28.",
    "172.29.",
    "172.30.",
    "172.31.",
    "::1",
    "fe80:",
    "fc00:",
    "localhost",
)


def fetch_ip_geolocation(client_ip: Optional[str]) -> ApproximateLocationResponse:
    """
    Queries free-tier IP geolocation (ip-api.com) with timeout and defensive fallback.
    Never persists raw IP addresses or requires browser GPS permission.
    """
    is_private = False
    if not client_ip or any(client_ip.startswith(prefix) for prefix in PRIVATE_IP_PREFIXES):
        is_private = True

    # In local development / loopback, query without IP to detect ISP regional exit node
    provider_url = "http://ip-api.com/json/" if is_private else f"http://ip-api.com/json/{client_ip}"

    try:
        resp = httpx.get(provider_url, timeout=2.5)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("status") == "success":
                return ApproximateLocationResponse(
                    city=data.get("city"),
                    region=data.get("regionName") or data.get("region"),
                    country=data.get("country"),
                    country_code=data.get("countryCode"),
                    latitude=data.get("lat"),
                    longitude=data.get("lon"),
                    approximate=True,
                    source="ip-api",
                    status="success",
                    message="Approximate regional location resolved via IP",
                )
            else:
                return ApproximateLocationResponse(
                    approximate=True,
                    source="ip-api",
                    status="unavailable",
                    message=data.get("message", "IP location not resolvable"),
                )
    except Exception as exc:
        logger.warning(f"IP location service lookup failed: {exc}")

    return ApproximateLocationResponse(
        approximate=True,
        source="none",
        status="unavailable",
        message="Approximate location unavailable",
    )
