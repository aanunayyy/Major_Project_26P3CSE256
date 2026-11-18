import pytest
from datetime import date
from fastapi import HTTPException

from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.routers.crops import list_categories, list_crops, list_crop_varieties
from app.routers.markets import list_markets, list_states
from app.routers.prices import list_prices


@pytest.fixture
def seeded_hierarchy_db(db_session):
    """Seed multi-category, multi-crop, multi-variety data into test database."""
    # 1. Crops across multiple categories
    c_wheat = Crop(name="Wheat (गेहूं)", hindi_name="गेहूं", category="Cereal")
    c_rice = Crop(name="Paddy / Rice (धान)", hindi_name="धान", category="Cereal")
    c_gram = Crop(name="Gram / Chana (चना)", hindi_name="चना", category="Pulse")
    c_arhar = Crop(name="Arhar / Tur (अरहर / तुअर)", hindi_name="अरहर / तुअर", category="Pulse")
    c_mustard = Crop(name="Mustard (सरसों)", hindi_name="सरसों", category="Oilseed")
    c_onion = Crop(name="Onion (प्याज)", hindi_name="प्याज", category="Vegetable")
    c_apple = Crop(name="Apple (सेब)", hindi_name="सेब", category="Fruit")

    db_session.add_all([c_wheat, c_rice, c_gram, c_arhar, c_mustard, c_onion, c_apple])
    db_session.commit()

    # 2. Markets across multiple states
    m_delhi = Market(name="Azadpur", state="NCT of Delhi", district="North Delhi", latitude=28.7166, longitude=77.1722)
    m_karnal = Market(name="Karnal", state="Haryana", district="Karnal", latitude=29.6857, longitude=76.9905)
    m_jaipur = Market(name="Jaipur", state="Rajasthan", district="Jaipur", latitude=26.8322, longitude=75.7610)
    m_indore = Market(name="Indore", state="Madhya Pradesh", district="Indore", latitude=22.7196, longitude=75.8577)

    db_session.add_all([m_delhi, m_karnal, m_jaipur, m_indore])
    db_session.commit()

    # 3. Price records with authentic varieties
    obs_date = date(2024, 6, 1)

    # Wheat varieties in Azadpur and Karnal
    db_session.add(PriceRecord(crop_id=c_wheat.id, market_id=m_delhi.id, observation_date=obs_date, min_price=2400, max_price=2600, modal_price=2500, variety="Lokwan"))
    db_session.add(PriceRecord(crop_id=c_wheat.id, market_id=m_delhi.id, observation_date=obs_date, min_price=2600, max_price=2800, modal_price=2700, variety="Sharbati"))
    db_session.add(PriceRecord(crop_id=c_wheat.id, market_id=m_karnal.id, observation_date=obs_date, min_price=2200, max_price=2300, modal_price=2250, variety="Dara"))

    # Rice varieties in Karnal and Delhi
    db_session.add(PriceRecord(crop_id=c_rice.id, market_id=m_karnal.id, observation_date=obs_date, min_price=3800, max_price=4000, modal_price=3900, variety="Basmati 1121"))
    db_session.add(PriceRecord(crop_id=c_rice.id, market_id=m_karnal.id, observation_date=obs_date, min_price=2100, max_price=2250, modal_price=2180, variety="Common (PR-106)"))
    db_session.add(PriceRecord(crop_id=c_rice.id, market_id=m_delhi.id, observation_date=obs_date, min_price=2600, max_price=2750, modal_price=2680, variety="Sona Masoori"))

    # Gram varieties in Indore and Jaipur
    db_session.add(PriceRecord(crop_id=c_gram.id, market_id=m_indore.id, observation_date=obs_date, min_price=5700, max_price=5900, modal_price=5800, variety="Desi"))
    db_session.add(PriceRecord(crop_id=c_gram.id, market_id=m_jaipur.id, observation_date=obs_date, min_price=8000, max_price=8400, modal_price=8200, variety="Kabuli"))

    db_session.commit()

    return {
        "wheat": c_wheat,
        "rice": c_rice,
        "gram": c_gram,
        "arhar": c_arhar,
        "mustard": c_mustard,
        "onion": c_onion,
        "apple": c_apple,
        "markets": [m_delhi, m_karnal, m_jaipur, m_indore],
    }


def test_get_categories_endpoint(db_session, seeded_hierarchy_db):
    """Test list_categories returns all distinct categories."""
    categories = list_categories(db=db_session)
    assert isinstance(categories, list)
    for cat in ["Cereal", "Pulse", "Oilseed", "Vegetable", "Fruit"]:
        assert cat in categories


def test_crops_filtering_by_category(db_session, seeded_hierarchy_db):
    """Test list_crops with category filter."""
    pulses = list_crops(category="Pulse", skip=0, limit=100, db=db_session)
    assert len(pulses) >= 2
    for p in pulses:
        assert p.category == "Pulse"

    cereals = list_crops(category="Cereal", skip=0, limit=100, db=db_session)
    assert len(cereals) >= 2
    for c in cereals:
        assert c.category == "Cereal"


def test_crop_varieties_endpoint(db_session, seeded_hierarchy_db):
    """Test list_crop_varieties returns distinct authentic varieties."""
    rice = seeded_hierarchy_db["rice"]
    varieties = list_crop_varieties(crop_id=rice.id, db=db_session)
    assert isinstance(varieties, list)
    assert "Basmati 1121" in varieties
    assert "Common (PR-106)" in varieties
    assert "Sona Masoori" in varieties

    wheat = seeded_hierarchy_db["wheat"]
    wheat_vars = list_crop_varieties(crop_id=wheat.id, db=db_session)
    assert "Sharbati" in wheat_vars
    assert "Lokwan" in wheat_vars
    assert "Dara" in wheat_vars


def test_crop_varieties_not_found(db_session, seeded_hierarchy_db):
    """Test 404 error when querying varieties for a non-existent crop ID."""
    with pytest.raises(HTTPException) as exc_info:
        list_crop_varieties(crop_id=999999, db=db_session)
    assert exc_info.value.status_code == 404
    assert "not found" in exc_info.value.detail.lower()


def test_market_filtering_by_crop_and_variety(db_session, seeded_hierarchy_db):
    """Test list_markets with crop_id and variety filters."""
    rice = seeded_hierarchy_db["rice"]
    markets = list_markets(crop_id=rice.id, variety="Basmati 1121", db=db_session)
    market_names = [m.name for m in markets]
    assert "Karnal" in market_names
    assert "Jaipur" not in market_names


def test_market_states_endpoint(db_session, seeded_hierarchy_db):
    """Test list_states returns available states."""
    states = list_states(crop_id=None, variety=None, db=db_session)
    assert isinstance(states, list)
    assert "Haryana" in states
    assert "NCT of Delhi" in states


def test_prices_filtering_by_variety_and_sorting(db_session, seeded_hierarchy_db):
    """Test list_prices filtered by crop, variety, and sorted by price."""
    wheat = seeded_hierarchy_db["wheat"]
    records = list_prices(
        crop_id=wheat.id,
        market_id=None,
        variety="Lokwan",
        state=None,
        start_date=None,
        end_date=None,
        sort_by="price",
        order="desc",
        limit=10,
        db=db_session,
    )
    assert len(records) > 0
    for r in records:
        assert r.variety == "Lokwan"
