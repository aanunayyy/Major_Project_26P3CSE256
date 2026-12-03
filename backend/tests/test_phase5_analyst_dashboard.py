from datetime import date, timedelta

from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.routers.insights import get_analyst_insights
from app.routers.prices import get_price_trends


def test_trends_with_arrivals_missing_and_partial_data(db_session):
    """
    Verify /prices/trends aggregates arrival_qty_tonnes accurately per date, isolates by variety,
    preserves None (not 0) when arrival records are missing, and tracks has_arrival_data accurately.
    """
    crop = Crop(name="Tomato", category="Vegetable")
    market = Market(name="Azadpur", state="Delhi", district="North Delhi")
    db_session.add_all([crop, market])
    db_session.commit()
    db_session.refresh(crop)
    db_session.refresh(market)

    # Multi-variety day 1 (both have arrivals -> summed), day 2 partial (1 None -> still sum non-null), day 3 (None)
    db_session.add_all([
        PriceRecord(
            crop_id=crop.id,
            market_id=market.id,
            observation_date=date(2024, 9, 1),
            min_price=2800.0,
            max_price=3200.0,
            modal_price=3000.0,
            variety="Desi",
            arrival_qty_tonnes=25.5,
        ),
        PriceRecord(
            crop_id=crop.id,
            market_id=market.id,
            observation_date=date(2024, 9, 1),
            min_price=3800.0,
            max_price=4200.0,
            modal_price=4000.0,
            variety="Hybrid",
            arrival_qty_tonnes=14.5,
        ),
        PriceRecord(
            crop_id=crop.id,
            market_id=market.id,
            observation_date=date(2024, 9, 2),
            min_price=2900.0,
            max_price=3100.0,
            modal_price=3000.0,
            variety="Desi",
            arrival_qty_tonnes=None,
        ),
        PriceRecord(
            crop_id=crop.id,
            market_id=market.id,
            observation_date=date(2024, 9, 3),
            min_price=3000.0,
            max_price=3200.0,
            modal_price=3100.0,
            variety="Desi",
            arrival_qty_tonnes=None,
        ),
    ])
    db_session.commit()

    # Combined varieties: 3 dates, 1 date with arrivals (25.5 + 14.5 = 40.0), 2 dates missing -> None
    combined = get_price_trends(crop_id=crop.id, market_id=market.id, variety=None, start_date=None, end_date=None, db=db_session)
    assert combined.total_data_points == 3
    assert combined.arrivals_data_points == 1
    assert combined.has_arrival_data is True
    assert combined.trends[0].modal_price == 3500.0
    assert combined.trends[0].arrival_qty_tonnes == 40.0
    assert combined.trends[1].arrival_qty_tonnes is None
    assert combined.trends[2].arrival_qty_tonnes is None

    # Hybrid variety only -> 1 date, exact 14.5 arrival tonnes
    hybrid_only = get_price_trends(crop_id=crop.id, market_id=market.id, variety="Hybrid", start_date=None, end_date=None, db=db_session)
    assert hybrid_only.total_data_points == 1
    assert hybrid_only.has_arrival_data is True
    assert hybrid_only.trends[0].modal_price == 4000.0
    assert hybrid_only.trends[0].arrival_qty_tonnes == 14.5

    # Crop/market without any arrival data -> has_arrival_data=False while prices load normally
    crop_no_arr = Crop(name="Mustard", category="Oilseed")
    db_session.add(crop_no_arr)
    db_session.commit()
    db_session.refresh(crop_no_arr)
    db_session.add(
        PriceRecord(
            crop_id=crop_no_arr.id,
            market_id=market.id,
            observation_date=date(2024, 9, 1),
            min_price=5000.0,
            max_price=5200.0,
            modal_price=5100.0,
            variety="Standard",
            arrival_qty_tonnes=None,
        )
    )
    db_session.commit()

    no_arr_trends = get_price_trends(crop_id=crop_no_arr.id, market_id=market.id, variety=None, start_date=None, end_date=None, db=db_session)
    assert no_arr_trends.total_data_points == 1
    assert no_arr_trends.has_arrival_data is False
    assert no_arr_trends.arrivals_data_points == 0
    assert no_arr_trends.trends[0].modal_price == 5100.0
    assert no_arr_trends.trends[0].arrival_qty_tonnes is None


def test_analyst_insights_empty_and_real_aggregation(db_session):
    """
    Verify /insights/analyst returns honest empty state on empty DB and accurately aggregates
    real states, inter-mandi spreads, and volatility audits while excluding zero-record markets.
    """
    empty_res = get_analyst_insights(db=db_session)
    assert empty_res.status == "empty"
    assert empty_res.total_price_records == 0
    assert empty_res.state_aggregates == []
    assert empty_res.inter_mandi_spreads == []
    assert empty_res.volatility_audit == []

    crop_wheat = Crop(name="Wheat", category="Cereal")
    crop_gram = Crop(name="Gram", category="Pulse")
    mkt_delhi = Market(name="Azadpur", state="Delhi", district="Delhi")
    mkt_mp = Market(name="Indore", state="Madhya Pradesh", district="Indore")
    mkt_empty = Market(name="EmptyTestMandi", state="Punjab", district="Ludhiana")
    db_session.add_all([crop_wheat, crop_gram, mkt_delhi, mkt_mp, mkt_empty])
    db_session.commit()
    for obj in (crop_wheat, crop_gram, mkt_delhi, mkt_mp, mkt_empty):
        db_session.refresh(obj)

    base = date(2024, 10, 1)
    # Seed 25 days for Wheat across Azadpur (~2600) and Indore (~2200) -> spread = 400
    for i in range(25):
        day = base + timedelta(days=i)
        db_session.add(
            PriceRecord(
                crop_id=crop_wheat.id,
                market_id=mkt_delhi.id,
                observation_date=day,
                min_price=2550.0,
                max_price=2650.0,
                modal_price=2600.0,
                variety="Sharbati",
                arrival_qty_tonnes=50.0,
            )
        )
        db_session.add(
            PriceRecord(
                crop_id=crop_wheat.id,
                market_id=mkt_mp.id,
                observation_date=day,
                min_price=2150.0,
                max_price=2250.0,
                modal_price=2200.0,
                variety="Lokwan",
                arrival_qty_tonnes=65.0,
            )
        )

    # Seed sparse 6 days for Gram in Indore -> insufficient_data in volatility_audit
    for i in range(6):
        db_session.add(
            PriceRecord(
                crop_id=crop_gram.id,
                market_id=mkt_mp.id,
                observation_date=base + timedelta(days=i),
                min_price=5500.0,
                max_price=5700.0,
                modal_price=5600.0,
                variety="Desi",
                arrival_qty_tonnes=30.0,
            )
        )
    db_session.commit()

    res = get_analyst_insights(db=db_session)
    assert res.status == "active"
    assert res.active_crops_count == 2
    assert res.active_markets_count == 2  # EmptyTestMandi excluded
    assert res.active_states_count == 2
    assert res.categories_count == 2
    assert res.total_price_records == 56

    state_names = {s.state for s in res.state_aggregates}
    assert state_names == {"Delhi", "Madhya Pradesh"}

    assert len(res.inter_mandi_spreads) == 1
    spread_item = res.inter_mandi_spreads[0]
    assert spread_item.crop_name == "Wheat"
    assert spread_item.high_market_name == "Azadpur"
    assert spread_item.low_market_name == "Indore"
    assert spread_item.spread == 400.0

    # 3 crop-market pairs: 2 evaluated Wheat series + 1 insufficient Gram series
    assert len(res.volatility_audit) == 3
    gram_audit = next(v for v in res.volatility_audit if v.crop_name == "Gram")
    assert gram_audit.status == "insufficient_data"
    assert gram_audit.risk_level == "INSUFFICIENT_DATA"
    assert gram_audit.anomaly_status == "insufficient_baseline"
