from datetime import date, timedelta
import pytest
from fastapi import HTTPException

from app.ml.trainer import PriceModelTrainer
from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.routers.forecasts import get_price_forecast
from app.routers.models import get_model_metrics
from app.services.forecast_service import MandiPriceForecastingService, InsufficientDataError


def test_variety_aware_forecasting_isolates_varieties(db_session, tmp_path):
    crop = Crop(name="RicePhase3", hindi_name="धान", category="Cereal")
    market = Market(name="KarnalPhase3", state="Haryana", district="Karnal")
    db_session.add_all([crop, market])
    db_session.commit()

    # Seed two distinct varieties at the same mandi with clearly separated price tiers
    # Basmati (~4000) has 50 observations; Common (~2200) has 50 observations
    recs = []
    for i in range(50):
        obs_dt = date(2024, 1, 1) + timedelta(days=i)
        recs.append(
            PriceRecord(
                crop_id=crop.id,
                market_id=market.id,
                observation_date=obs_dt,
                min_price=3900.0,
                max_price=4100.0,
                modal_price=4000.0 + (i % 4) * 10,
                variety="Basmati 1121",
                price_unit="INR/Quintal",
            )
        )
        recs.append(
            PriceRecord(
                crop_id=crop.id,
                market_id=market.id,
                observation_date=obs_dt,
                min_price=2100.0,
                max_price=2300.0,
                modal_price=2200.0 + (i % 4) * 5,
                variety="Common (PR-106)",
                price_unit="INR/Quintal",
            )
        )
    db_session.add_all(recs)
    db_session.commit()

    svc = MandiPriceForecastingService(db_session, model_dir=str(tmp_path))

    # Generating forecast for Basmati 1121 stays in ~4000 tier
    fc_basmati = svc.generate_forecast(crop.id, market.id, horizon_days=7, variety="Basmati 1121")
    assert len(fc_basmati.forecasts) == 7
    assert 3800.0 <= fc_basmati.forecasts[0].predicted_modal_price <= 4250.0

    # Generating forecast for Common (PR-106) stays in ~2200 tier (NOT mixed with Basmati!)
    fc_common = svc.generate_forecast(crop.id, market.id, horizon_days=7, variety="Common (PR-106)")
    assert len(fc_common.forecasts) == 7
    assert 2000.0 <= fc_common.forecasts[0].predicted_modal_price <= 2400.0

    # Unfiltered default call uses primary artifact's variety cleanly without mixing lags
    fc_default = svc.generate_forecast(crop.id, market.id, horizon_days=7)
    assert len(fc_default.forecasts) == 7


def test_forecast_insufficient_data_returns_422_without_fabrication(db_session, tmp_path, monkeypatch):
    crop = Crop(name="SparseWheatP3", category="Cereal")
    market = Market(name="SparseMandiP3", state="Punjab", district="Ludhiana")
    db_session.add_all([crop, market])
    db_session.commit()

    for i in range(10):
        db_session.add(
            PriceRecord(
                crop_id=crop.id,
                market_id=market.id,
                observation_date=date(2024, 5, 1) + timedelta(days=i),
                min_price=2100.0,
                max_price=2200.0,
                modal_price=2150.0,
                variety="Dara",
            )
        )
    db_session.commit()

    from app.core.config import settings
    monkeypatch.setattr(settings, "MODEL_DIR", str(tmp_path))

    # Sparse data (< 40 rows) must raise HTTP 422 InsufficientDataError, NOT 404 or fabricated predictions
    with pytest.raises(HTTPException) as exc:
        get_price_forecast(crop_id=crop.id, market_id=market.id, horizon_days=7, variety="Dara", db=db_session)
    assert exc.value.status_code == 422
    assert "insufficient" in str(exc.value.detail).lower()

    # Requesting a variety with 0 records in that mandi must also raise 422
    with pytest.raises(HTTPException) as exc_var:
        get_price_forecast(crop_id=crop.id, market_id=market.id, horizon_days=7, variety="Sharbati", db=db_session)
    assert exc_var.value.status_code == 422
    assert "no historical" in str(exc_var.value.detail).lower()


def test_models_metrics_default_limit_exceeds_55(db_session):
    crop = Crop(name="MetricCrop", category="Cereal")
    market = Market(name="MetricMarket", state="Haryana", district="Karnal")
    db_session.add_all([crop, market])
    db_session.commit()

    from app.models.model_metric import ModelMetric
    for i in range(60):
        db_session.add(
            ModelMetric(
                model_name="HistGradientBoostingRegressor",
                model_version="v1.0",
                crop_name=f"Crop_{i}",
                market_name="MetricMarket",
                crop_id=crop.id,
                market_id=market.id,
                train_samples=240,
                test_samples=60,
                mae=10.0,
                rmse=12.0,
                mape=1.5,
                baseline_mae=15.0,
                baseline_rmse=18.0,
                baseline_mape=2.1,
                r2_score=0.9,
            )
        )
    db_session.commit()

    # Default call without explicit limit returns more than 55 rows
    res = get_model_metrics(crop_id=None, market_id=None, db=db_session)
    assert len(res) == 60
