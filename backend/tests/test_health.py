from app.main import root_status
from app.routers.health import get_health


def test_root_endpoint():
    data = root_status()
    assert data["status"] == "online"
    assert "Smart Agri Market Intelligence Platform" in data["platform"]


def test_health_endpoint():
    data = get_health()
    assert data.status == "healthy"
    assert data.database == "sqlite"
    assert data.version == "1.0.0"
