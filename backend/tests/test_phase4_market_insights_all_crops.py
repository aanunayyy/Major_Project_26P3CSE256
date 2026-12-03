from datetime import date, timedelta

from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.routers.insights import detect_price_anomalies
from app.routers.market_comparison import get_market_risk
from app.services.anomaly_service import PriceAnomalyDetectionService
from app.services.risk_service import MarketRiskAnalysisService


def _seed_crop_and_market(db_session, crop_name="Paddy", market_name="Karnal"):
    crop = Crop(name=crop_name, category="Cereal")
    market = Market(name=market_name, state="Haryana", district=market_name)
    db_session.add_all([crop, market])
    db_session.commit()
    db_session.refresh(crop)
    db_session.refresh(market)
    return crop, market


def test_multi_variety_daily_aggregation_and_variety_isolation(db_session):
    """
    Coexisting varieties in the same mandi must NOT interleave into fake volatility
    when variety=None, and must isolate cleanly when a specific variety is selected.
    """
    crop, market = _seed_crop_and_market(db_session, "Paddy", "Karnal")
    base_day = date(2024, 6, 1)

    for i in range(30):
        day = base_day + timedelta(days=i)
        db_session.add(
            PriceRecord(
                crop_id=crop.id,
                market_id=market.id,
                observation_date=day,
                min_price=3950.0,
                max_price=4050.0,
                modal_price=4000.0,
                variety="Basmati",
            )
        )
        db_session.add(
            PriceRecord(
                crop_id=crop.id,
                market_id=market.id,
                observation_date=day,
                min_price=1950.0,
                max_price=2050.0,
                modal_price=2000.0,
                variety="Common",
            )
        )
    db_session.commit()

    risk_svc = MarketRiskAnalysisService(db_session)
    anomaly_svc = PriceAnomalyDetectionService(db_session)

    # All varieties combined -> averaged per day to 3000.0, zero false volatility or false anomalies
    risk_all = risk_svc.evaluate_market_risk(crop.id, market.id, window_days=30, variety=None)
    assert risk_all.status == "evaluated"
    assert risk_all.coefficient_of_variation_pct == 0.0
    assert risk_all.risk_level == "LOW"
    assert risk_all.recent_7d_change_pct == 0.0
    assert "0.0%" in risk_all.risk_summary

    anom_all = anomaly_svc.detect_anomalies(crop.id, market.id, window_size=21, variety=None)
    assert anom_all.status == "analyzed"
    assert anom_all.anomalies_detected_count == 0

    # Specific variety Basmati vs Common via router endpoints (pass concrete ints/floats, not FastAPI Query defaults)
    risk_basmati = get_market_risk(crop_id=crop.id, market_id=market.id, window_days=30, variety="Basmati", db=db_session)
    risk_common = get_market_risk(crop_id=crop.id, market_id=market.id, window_days=30, variety="Common", db=db_session)
    assert risk_basmati.status == "evaluated"
    assert risk_common.status == "evaluated"
    assert risk_basmati.mean_price == 4000.0
    assert risk_common.mean_price == 2000.0
    assert risk_basmati.coefficient_of_variation_pct == 0.0
    assert risk_common.coefficient_of_variation_pct == 0.0

    # Unknown variety returns insufficient_data cleanly
    risk_missing = risk_svc.evaluate_market_risk(crop.id, market.id, window_days=30, variety="NonExistent")
    assert risk_missing.status == "insufficient_data"


def test_anomaly_detection_isolates_spike_by_variety(db_session):
    """A real price spike in one variety triggers for that variety without polluting the other."""
    crop, market = _seed_crop_and_market(db_session, "Wheat", "Kota")
    base_day = date(2024, 7, 1)

    for i in range(28):
        day = base_day + timedelta(days=i)
        sharbati_modal = 3200.0 if i == 25 else 2400.0 + ((i % 5) - 2) * 10.0
        lokwan_modal = 2100.0 + ((i % 5) - 2) * 10.0
        db_session.add(
            PriceRecord(
                crop_id=crop.id,
                market_id=market.id,
                observation_date=day,
                min_price=sharbati_modal - 50,
                max_price=sharbati_modal + 50,
                modal_price=sharbati_modal,
                variety="Sharbati",
            )
        )
        db_session.add(
            PriceRecord(
                crop_id=crop.id,
                market_id=market.id,
                observation_date=day,
                min_price=lokwan_modal - 50,
                max_price=lokwan_modal + 50,
                modal_price=lokwan_modal,
                variety="Lokwan",
            )
        )
    db_session.commit()

    anom_sharbati = detect_price_anomalies(
        crop_id=crop.id, market_id=market.id, window_size=21, z_threshold=2.5, variety="Sharbati", db=db_session
    )
    anom_lokwan = detect_price_anomalies(
        crop_id=crop.id, market_id=market.id, window_size=21, z_threshold=2.5, variety="Lokwan", db=db_session
    )

    assert anom_sharbati.status == "analyzed"
    assert anom_sharbati.anomalies_detected_count == 1
    assert anom_sharbati.anomalies[0].anomaly_type == "SPIKE"
    assert anom_lokwan.status == "analyzed"
    assert anom_lokwan.anomalies_detected_count == 0


def test_partial_and_sparse_insufficient_data_handling(db_session):
    """
    12 observations: Risk evaluation (>=10) succeeds while Anomalies (<21) reports insufficient_baseline.
    5 observations: Both return insufficient statuses with no fabricated statistics.
    """
    crop_partial, market_partial = _seed_crop_and_market(db_session, "Maize", "Davangere")
    base_day = date(2024, 8, 1)

    for i in range(12):
        price = 2000.0 + i * 25.0
        db_session.add(
            PriceRecord(
                crop_id=crop_partial.id,
                market_id=market_partial.id,
                observation_date=base_day + timedelta(days=i),
                min_price=price - 40,
                max_price=price + 40,
                modal_price=price,
                variety="Hybrid",
            )
        )

    crop_sparse = Crop(name="Barley", category="Cereal")
    db_session.add(crop_sparse)
    db_session.commit()
    db_session.refresh(crop_sparse)

    for i in range(5):
        price = 1800.0 + i * 10.0
        db_session.add(
            PriceRecord(
                crop_id=crop_sparse.id,
                market_id=market_partial.id,
                observation_date=base_day + timedelta(days=i),
                min_price=price - 20,
                max_price=price + 20,
                modal_price=price,
                variety="Standard",
            )
        )
    db_session.commit()

    # Partial case: 12 records
    partial_risk = get_market_risk(crop_id=crop_partial.id, market_id=market_partial.id, window_days=30, db=db_session)
    partial_anom = detect_price_anomalies(crop_id=crop_partial.id, market_id=market_partial.id, window_size=21, z_threshold=2.5, db=db_session)
    assert partial_risk.status == "evaluated"
    assert partial_risk.coefficient_of_variation_pct is not None
    assert partial_anom.status == "insufficient_baseline"
    assert partial_anom.anomalies_detected_count == 0
    assert partial_anom.anomalies == []

    # Sparse case: 5 records
    sparse_risk = get_market_risk(crop_id=crop_sparse.id, market_id=market_partial.id, window_days=30, db=db_session)
    sparse_anom = detect_price_anomalies(crop_id=crop_sparse.id, market_id=market_partial.id, window_size=21, z_threshold=2.5, db=db_session)
    assert sparse_risk.status == "insufficient_data"
    assert sparse_risk.coefficient_of_variation_pct is None
    assert sparse_risk.recent_7d_change_pct is None
    assert sparse_anom.status == "insufficient_baseline"
    assert sparse_anom.anomalies == []
