from datetime import date
from app.routers.crops import list_crops, add_crop
from app.routers.markets import list_markets, add_market
from app.routers.prices import list_prices, add_price
from app.routers.insights import get_insights_summary
from app.schemas.crop import CropCreate
from app.schemas.market import MarketCreate
from app.schemas.price import PriceRecordCreate


def test_empty_crops_endpoint(db_session):
    res = list_crops(skip=0, limit=100, db=db_session)
    assert res == []


def test_empty_markets_endpoint(db_session):
    res = list_markets(state=None, skip=0, limit=100, db=db_session)
    assert res == []


def test_empty_prices_endpoint(db_session):
    res = list_prices(crop_id=None, market_id=None, start_date=None, end_date=None, limit=500, db=db_session)
    assert res == []


def test_empty_insights_summary(db_session):
    data = get_insights_summary(db=db_session)
    assert data.total_crops == 0
    assert data.total_markets == 0
    assert data.total_price_records == 0
    assert data.status == "empty"
    assert "No price records currently recorded" in data.message


def test_create_and_retrieve_crop_and_market(db_session):
    # Add a crop
    crop_in = CropCreate(
        name="Wheat (गेहूं)",
        hindi_name="गेहूं",
        category="Cereal",
        standard_unit="Quintal",
    )
    crop_data = add_crop(crop_in=crop_in, db=db_session)
    assert crop_data.name == "Wheat (गेहूं)"
    crop_id = crop_data.id

    # Add a market
    market_in = MarketCreate(
        name="Azadpur Mandi",
        state="Delhi",
        district="North Delhi",
        latitude=28.7166,
        longitude=77.1722,
    )
    market_data = add_market(market_in=market_in, db=db_session)
    assert market_data.name == "Azadpur Mandi"
    market_id = market_data.id

    # Add a price record
    price_in = PriceRecordCreate(
        crop_id=crop_id,
        market_id=market_id,
        observation_date=date(2026, 10, 25),
        min_price=2200.0,
        max_price=2450.0,
        modal_price=2350.0,
        variety="Dara",
        grade="FAQ",
        price_unit="INR/Quintal",
        source="Agmarknet",
    )
    price_data = add_price(price_in=price_in, db=db_session)
    assert price_data.modal_price == 2350.0
    assert price_data.crop_name == "Wheat (गेहूं)"

    # Verify summary updates with real calculation
    summary_data = get_insights_summary(db=db_session)
    assert summary_data.total_crops >= 1
    assert summary_data.total_markets >= 1
    assert summary_data.total_price_records >= 1
    assert summary_data.average_modal_price == 2350.0
    assert summary_data.status == "active"
