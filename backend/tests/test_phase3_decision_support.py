from datetime import date, timedelta
import pytest
from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.services.transport_service import TransportationCostService, calculate_haversine_distance
from app.services.net_return_service import NetReturnService
from app.services.risk_service import MarketRiskAnalysisService
from app.services.anomaly_service import PriceAnomalyDetectionService
from app.services.opportunity_service import MarketOpportunityScoringEngine
from app.schemas.market_comparison import NetReturnCalculationRequest


def test_haversine_distance_calculation():
    # Delhi (28.7166, 77.1722) to Jaipur (26.8322, 75.7610)
    dist = calculate_haversine_distance(28.7166, 77.1722, 26.8322, 75.7610)
    assert 220 < dist < 260


def test_transport_cost_service(db_session):
    m1 = Market(name="TestDelhiMandi", state="Delhi", district="North", latitude=28.7166, longitude=77.1722)
    m2 = Market(name="TestJaipurMandi", state="Rajasthan", district="Jaipur", latitude=26.8322, longitude=75.7610)
    db_session.add_all([m1, m2])
    db_session.commit()

    service = TransportationCostService(db_session)

    # 1. Coordinate-based distance
    res = service.calculate_transport_cost(
        dest_market_id=m2.id,
        origin_market_id=m1.id,
        cost_per_km=3.50,
        quantity_quintals=20.0,
    )
    assert res.distance_km > 250  # includes winding factor
    assert res.total_transport_cost > 0
    assert res.cost_per_quintal == round(res.total_transport_cost / 20.0, 2)
    assert "estimate" in res.disclaimer.lower()

    # 2. Manual distance override
    res_manual = service.calculate_transport_cost(
        dest_market_id=m2.id,
        manual_distance_km=50.0,
        cost_per_km=4.0,
        quantity_quintals=10.0,
    )
    assert res_manual.distance_km == 50.0
    assert res_manual.total_transport_cost == 200.0
    assert res_manual.cost_per_quintal == 20.0

    # 3. Same mandi (distance 0)
    res_same = service.calculate_transport_cost(
        dest_market_id=m1.id,
        origin_market_id=m1.id,
    )
    assert res_same.distance_km == 0.0
    assert res_same.total_transport_cost == 0.0


def test_net_return_calculation(db_session):
    crop = Crop(name="NetReturnCrop", standard_unit="Quintal")
    market = Market(name="NetReturnMarket", state="Haryana", district="Karnal", latitude=29.6857, longitude=76.9905)
    db_session.add_all([crop, market])
    db_session.commit()

    # Seed 1 actual price record
    db_session.add(
        PriceRecord(
            crop_id=crop.id,
            market_id=market.id,
            observation_date=date(2024, 6, 1),
            min_price=2200,
            max_price=2400,
            modal_price=2300,
        )
    )
    db_session.commit()

    service = NetReturnService(db_session)
    req = NetReturnCalculationRequest(
        crop_id=crop.id,
        market_id=market.id,
        quantity_quintals=10.0,
        unit_price=2300.0,
        manual_distance_km=20.0,
        cost_per_km=3.50,
        mandi_cess_percent=1.5,
        handling_charge_per_quintal=15.0,
    )
    res = service.calculate_net_return(req)

    # Gross = 2300 * 10 = 23000
    # Transport = 20 * 3.5 = 70
    # Cess = 23000 * 0.015 = 345
    # Handling = 15 * 10 = 150
    # Deductions = 70 + 345 + 150 = 565
    # Net = 23000 - 565 = 22435
    assert res.gross_revenue == 23000.0
    assert res.transport_cost == 70.0
    assert res.mandi_cess_amount == 345.0
    assert res.handling_charges == 150.0
    assert res.total_deductions == 565.0
    assert res.net_return == 22435.0
    assert res.net_return_per_quintal == 2243.5


def test_risk_analysis_service(db_session):
    crop = Crop(name="RiskCrop", standard_unit="Quintal")
    market = Market(name="RiskMarket", state="Punjab", district="Khanna")
    db_session.add_all([crop, market])
    db_session.commit()

    service = MarketRiskAnalysisService(db_session)

    # 1. Insufficient data (< 10 records)
    res_sparse = service.evaluate_market_risk(crop.id, market.id, window_days=30)
    assert res_sparse.status == "insufficient_data"
    assert "Limited" in res_sparse.volatility_label

    # 2. Add 20 records with stable price (low volatility)
    for i in range(20):
        db_session.add(
            PriceRecord(
                crop_id=crop.id,
                market_id=market.id,
                observation_date=date(2024, 1, 1) + timedelta(days=i),
                min_price=2200,
                max_price=2250,
                modal_price=2220 + (i % 2) * 5,
            )
        )
    db_session.commit()

    res_stable = service.evaluate_market_risk(crop.id, market.id, window_days=30)
    assert res_stable.status == "evaluated"
    assert res_stable.coefficient_of_variation_pct < 2.5
    assert "Lower" in res_stable.volatility_label
    assert "Historical volatility" in res_stable.disclaimer


def test_anomaly_detection_service(db_session):
    crop = Crop(name="AnomalyCrop", standard_unit="Quintal")
    market = Market(name="AnomalyMarket", state="Maharashtra", district="Nashik")
    db_session.add_all([crop, market])
    db_session.commit()

    service = PriceAnomalyDetectionService(db_session)

    # 1. Insufficient baseline (< 21 records)
    res_sparse = service.detect_anomalies(crop.id, market.id, window_size=21)
    assert res_sparse.status == "insufficient_baseline"
    assert res_sparse.anomalies_detected_count == 0

    # 2. Add 25 records with one sharp spike at index 22
    for i in range(25):
        price = 1500.0 if i != 22 else 3500.0  # huge spike
        db_session.add(
            PriceRecord(
                crop_id=crop.id,
                market_id=market.id,
                observation_date=date(2024, 1, 1) + timedelta(days=i),
                min_price=price - 50,
                max_price=price + 50,
                modal_price=price,
            )
        )
    db_session.commit()

    res_anom = service.detect_anomalies(crop.id, market.id, window_size=21, z_threshold=2.5)
    assert res_anom.status == "analyzed"
    assert res_anom.anomalies_detected_count >= 1
    detected = res_anom.anomalies[0]
    assert detected.alert_type == "Statistical Spike"
    assert detected.modal_price == 3500.0


from app.routers.market_comparison import (
    compare_mandis_for_crop,
    calculate_single_market_net_return,
    get_market_opportunities,
    get_market_risk,
)
from app.routers.insights import detect_price_anomalies


def test_market_comparison_api_endpoints(db_session):
    crop = Crop(name="CompareCrop", standard_unit="Quintal")
    m1 = Market(name="MandiA", state="StateX", district="Dist1", latitude=28.0, longitude=77.0)
    m2 = Market(name="MandiB", state="StateX", district="Dist2", latitude=28.5, longitude=77.5)
    db_session.add_all([crop, m1, m2])
    db_session.commit()

    # Seed price observations for both mandis
    today = date(2024, 8, 1)
    for i in range(15):
        d = today - timedelta(days=i)
        db_session.add(PriceRecord(crop_id=crop.id, market_id=m1.id, observation_date=d, min_price=2000, max_price=2100, modal_price=2050))
        db_session.add(PriceRecord(crop_id=crop.id, market_id=m2.id, observation_date=d, min_price=2200, max_price=2300, modal_price=2250))
    db_session.commit()

    # 1. Compare mandis endpoint
    res = compare_mandis_for_crop(crop_id=crop.id, quantity_quintals=15.0, origin_market_id=m1.id, db=db_session)
    assert res.compared_markets_count == 2
    assert len(res.recommendations) == 2
    top = res.recommendations[0]
    assert 0 <= top.opportunity_score <= 100
    assert top.rank == 1
    assert "net_return_score_max_60" in top.score_breakdown

    # 2. Single net-return post endpoint
    net_req = NetReturnCalculationRequest(
        crop_id=crop.id,
        market_id=m2.id,
        quantity_quintals=10.0,
        manual_distance_km=30.0,
        cost_per_km=3.5,
    )
    net_res = calculate_single_market_net_return(request=net_req, db=db_session)
    assert net_res.gross_revenue > 0
    assert net_res.net_return > 0

    # 3. Market opportunities endpoint
    opps = get_market_opportunities(crop_id=crop.id, quantity_quintals=10.0, origin_market_id=m1.id, cost_per_km=3.5, db=db_session)
    assert len(opps) == 2

    # 4. Market risk endpoint
    risk_res = get_market_risk(crop_id=crop.id, market_id=m1.id, window_days=30, db=db_session)
    assert risk_res.status == "evaluated"

    # 5. Anomalies endpoint
    anom_res = detect_price_anomalies(crop_id=crop.id, market_id=m1.id, window_size=21, z_threshold=2.5, db=db_session)
    assert anom_res.status in ("analyzed", "insufficient_baseline")
