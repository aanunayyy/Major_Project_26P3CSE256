from datetime import date
from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.routers.crops import list_crops, list_crop_varieties
from app.routers.markets import list_markets, list_states
from app.routers.prices import list_prices


def test_crop_prices_dynamic_dependent_filters_and_search(db_session):
    c_rice = Crop(name="Paddy / Rice (धान)", hindi_name="धान", category="Cereal")
    c_wheat = Crop(name="Wheat (गेहूं)", hindi_name="गेहूं", category="Cereal")
    c_mango = Crop(name="Mango (आम)", hindi_name="आम", category="Fruit")
    db_session.add_all([c_rice, c_wheat, c_mango])
    db_session.commit()

    m_azadpur = Market(name="Azadpur", state="Nct Of Delhi", district="North Delhi", latitude=28.7166, longitude=77.1722)
    m_amritsar = Market(name="Amritsar", state="Punjab", district="Amritsar", latitude=31.6340, longitude=74.8723)
    m_karnal = Market(name="Karnal", state="Haryana", district="Karnal", latitude=29.6857, longitude=76.9905)
    m_varanasi = Market(name="Varanasi", state="Uttar Pradesh", district="Varanasi", latitude=25.3176, longitude=82.9739)
    db_session.add_all([m_azadpur, m_amritsar, m_karnal, m_varanasi])
    db_session.commit()

    db_session.add_all([
        PriceRecord(
            crop_id=c_rice.id, market_id=m_karnal.id, observation_date=date(2024, 5, 10),
            min_price=3600, max_price=4000, modal_price=3850, variety="Basmati 1121", arrival_qty_tonnes=120.5,
        ),
        PriceRecord(
            crop_id=c_rice.id, market_id=m_amritsar.id, observation_date=date(2024, 5, 11),
            min_price=2100, max_price=2300, modal_price=2200, variety="Common (PR-106)", arrival_qty_tonnes=95.0,
        ),
        PriceRecord(
            crop_id=c_rice.id, market_id=m_azadpur.id, observation_date=date(2024, 5, 12),
            min_price=2700, max_price=2900, modal_price=2800, variety="Sona Masoori", arrival_qty_tonnes=60.0,
        ),
        PriceRecord(
            crop_id=c_wheat.id, market_id=m_azadpur.id, observation_date=date(2024, 5, 12),
            min_price=2500, max_price=2700, modal_price=2600, variety="Sharbati", arrival_qty_tonnes=210.0,
        ),
        PriceRecord(
            crop_id=c_mango.id, market_id=m_varanasi.id, observation_date=date(2024, 6, 1),
            min_price=4100, max_price=4700, modal_price=4400, variety="Langra", arrival_qty_tonnes=45.0,
        ),
    ])
    db_session.commit()

    # 1. Selecting Rice populates only Rice varieties, states, and mandis
    rice_vars = list_crop_varieties(crop_id=c_rice.id, db=db_session)
    assert rice_vars == ["Basmati 1121", "Common (PR-106)", "Sona Masoori"]
    rice_states = list_states(crop_id=c_rice.id, db=db_session)
    assert rice_states == ["Haryana", "Nct Of Delhi", "Punjab"]
    assert "Uttar Pradesh" not in rice_states
    rice_mkts = [m.name for m in list_markets(crop_id=c_rice.id, db=db_session)]
    assert rice_mkts == ["Karnal", "Azadpur", "Amritsar"]

    # 2. Selecting Rice variety "Basmati 1121" narrows state & mandi strictly to Haryana / Karnal
    basmati_states = list_states(crop_id=c_rice.id, variety="Basmati 1121", db=db_session)
    assert basmati_states == ["Haryana"]
    basmati_mkts = [m.name for m in list_markets(crop_id=c_rice.id, variety="Basmati 1121", db=db_session)]
    assert basmati_mkts == ["Karnal"]

    # 3. Switching crop to Wheat refreshes options completely
    assert list_crop_varieties(crop_id=c_wheat.id, db=db_session) == ["Sharbati"]
    assert list_states(crop_id=c_wheat.id, db=db_session) == ["Nct Of Delhi"]

    # 4. Category filter populates only Fruit crops/states/mandis/prices
    fruit_crops = [c.name for c in list_crops(category="Fruit", db=db_session)]
    assert fruit_crops == ["Mango (आम)"]
    assert list_states(category="Fruit", db=db_session) == ["Uttar Pradesh"]
    fruit_prices = list_prices(category="Fruit", db=db_session)
    assert len(fruit_prices) == 1
    assert fruit_prices[0].crop_name == "Mango (आम)"
    assert fruit_prices[0].arrival_qty_tonnes == 45.0

    # 5. Free-text search + combined filters retrieve exact matching records & empty for mismatch
    search_hits = list_prices(search="Basmati", db=db_session)
    assert len(search_hits) == 1
    assert search_hits[0].modal_price == 3850.0
    assert search_hits[0].arrival_qty_tonnes == 120.5

    empty_hits = list_prices(crop_id=c_rice.id, variety="Basmati 1121", state="Punjab", db=db_session)
    assert empty_hits == []
