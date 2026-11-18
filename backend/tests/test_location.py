from unittest.mock import patch, MagicMock
from app.routers.location import get_approximate_location
from app.services.location_service import fetch_ip_geolocation
from app.schemas.location import ApproximateLocationResponse


def test_approximate_location_mock_success():
    """Verify successful location parsing when provider responds."""
    mock_payload = {
        "status": "success",
        "city": "Jaipur",
        "regionName": "Rajasthan",
        "country": "India",
        "countryCode": "IN",
        "lat": 26.9124,
        "lon": 75.7873,
    }

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = mock_payload

    with patch("httpx.get", return_value=mock_resp):
        res = fetch_ip_geolocation("14.139.241.1")
        assert res.status == "success"
        assert res.city == "Jaipur"
        assert res.region == "Rajasthan"
        assert res.country == "India"
        assert res.approximate is True


def test_approximate_location_mock_timeout_fallback():
    """Verify graceful fallback to unavailable on network timeout without 500 error."""
    with patch("httpx.get", side_effect=Exception("Connection timed out")):
        res = fetch_ip_geolocation("127.0.0.1")
        assert res.status == "unavailable"
        assert res.approximate is True
        assert res.city is None


def test_approximate_location_router_with_request_header():
    """Verify router extracts forwarded client IP and delegates to service."""
    mock_req = MagicMock()
    mock_req.headers.get.return_value = "103.21.244.2, 127.0.0.1"

    mock_val = ApproximateLocationResponse(
        city="Pune",
        region="Maharashtra",
        country="India",
        country_code="IN",
        latitude=18.5204,
        longitude=73.8567,
        approximate=True,
        source="ip-api",
        status="success",
    )

    with patch("app.routers.location.fetch_ip_geolocation", return_value=mock_val) as mock_fetch:
        res = get_approximate_location(mock_req)
        mock_fetch.assert_called_once_with("103.21.244.2")
        assert res.city == "Pune"
        assert res.region == "Maharashtra"
        assert res.status == "success"
