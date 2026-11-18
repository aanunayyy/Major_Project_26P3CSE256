from datetime import date, timedelta
import pytest
from fastapi import HTTPException
from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.routers.prices import get_price_trends
from app.routers.models import get_model_metrics
from app.routers.forecasts import get_price_forecast
from app.routers.admin import trigger_data_import
from app.schemas.admin import DataImportRequest


def test_trends_endpoint(db_session):
    # Seed 2 dates of prices
    crop = Crop(name="TrendsWheat", standard_unit="Quintal")
    market = Market(name="TrendsAzadpur", state="Delhi", district="North Delhi")
    db_session.add_all([crop, market])
    db_session.commit()

    db_session.add(
        PriceRecord(
            crop_id=crop.id,
            market_id=market.id,
            observation_date=date(2024, 6, 1),
            min_price=2200,
            max_price=2300,
            modal_price=2250,
        )
    )
    db_session.add(
        PriceRecord(
            crop_id=crop.id,
            market_id=market.id,
            observation_date=date(2024, 6, 2),
            min_price=2220,
            max_price=2320,
            modal_price=2270,
        )
    )
    db_session.commit()

    data = get_price_trends(crop_id=crop.id, market_id=market.id, start_date=None, end_date=None, db=db_session)
    assert data.total_data_points == 2
    assert len(data.trends) == 2
    assert data.trends[0].modal_price == 2250.0
    assert data.trends[1].modal_price == 2270.0


def test_models_metrics_endpoint(db_session):
    metrics = get_model_metrics(crop_id=None, market_id=None, limit=50, db=db_session)
    assert isinstance(metrics, list)


def test_forecast_endpoint_unsupported_crop(db_session):
    with pytest.raises(HTTPException) as exc:
        get_price_forecast(crop_id=99999, market_id=99999, horizon_days=7, db=db_session)
    assert exc.value.status_code == 404
    assert "not found" in str(exc.value.detail).lower()


def test_admin_import_missing_file_error(db_session):
    with pytest.raises(HTTPException) as exc:
        trigger_data_import(request=DataImportRequest(file_path="non_existent_path.csv"), db=db_session)
    assert exc.value.status_code == 404
