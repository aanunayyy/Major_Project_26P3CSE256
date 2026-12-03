from datetime import date, timedelta
import pytest

from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.schemas.assistant import AssistantQueryRequest
from app.routers.assistant import query_assistant
from app.services import crop_service, market_service
from app.routers.prices import get_price_trends
from app.services.opportunity_service import MarketOpportunityScoringEngine


@pytest.fixture
def phase1_db(db_session):
    """Seed representative composite-named crops, mandis (including Nashik & Shimla), and historical records."""
    c_wheat = Crop(name="Wheat (गेहूं)", hindi_name="गेहूं", category="Cereal")
    c_arhar = Crop(name="Arhar / Tur (अरहर / तुअर)", hindi_name="अरहर / तुअर", category="Pulse")
    c_moong = Crop(name="Moong (मूंग)", hindi_name="मूंग", category="Pulse")
    c_mango = Crop(name="Mango (आम)", hindi_name="आम", category="Fruit")
    c_empty = Crop(name="Barley (जौ)", hindi_name="जौ", category="Cereal")
    db_session.add_all([c_wheat, c_arhar, c_moong, c_mango, c_empty])
    db_session.commit()

    m_azadpur = Market(name="Azadpur", state="Nct Of Delhi", district="North Delhi", latitude=28.7166, longitude=77.1722)
    m_nashik = Market(name="Nashik", state="Maharashtra", district="Nashik", latitude=19.9975, longitude=73.7898)
    m_indore = Market(name="Indore", state="Madhya Pradesh", district="Indore", latitude=22.7196, longitude=75.8577)
    m_kanpur = Market(name="Kanpur", state="Uttar Pradesh", district="Kanpur", latitude=26.4499, longitude=80.3319)
    db_session.add_all([m_azadpur, m_nashik, m_indore, m_kanpur])
    db_session.commit()

    # Older 2024 historical records to test historical disclosure & insufficient forecast count (< 40)
    hist_dates = [date(2024, 12, d) for d in range(1, 16)]
    for idx, dt in enumerate(hist_dates):
        db_session.add(
            PriceRecord(
                crop_id=c_wheat.id,
                market_id=m_azadpur.id,
                observation_date=dt,
                min_price=2400.0 + idx * 10,
                max_price=2600.0 + idx * 10,
                modal_price=2500.0 + idx * 10,
                variety="Sharbati",
                price_unit="₹/Quintal",
            )
        )
        db_session.add(
            PriceRecord(
                crop_id=c_wheat.id,
                market_id=m_nashik.id,
                observation_date=dt,
                min_price=2550.0,
                max_price=2750.0,
                modal_price=2650.0,
                variety="Lokwan",
                price_unit="₹/Quintal",
            )
        )

    db_session.add(
        PriceRecord(
            crop_id=c_arhar.id,
            market_id=m_indore.id,
            observation_date=date(2024, 12, 20),
            min_price=8800.0,
            max_price=9400.0,
            modal_price=9100.0,
            variety="Red / Desi",
            price_unit="₹/Quintal",
        )
    )
    db_session.add(
        PriceRecord(
            crop_id=c_moong.id,
            market_id=m_indore.id,
            observation_date=date(2024, 12, 21),
            min_price=7200.0,
            max_price=7800.0,
            modal_price=7500.0,
            variety="Green Gram (Whole)",
            price_unit="₹/Quintal",
        )
    )
    db_session.add(
        PriceRecord(
            crop_id=c_mango.id,
            market_id=m_kanpur.id,
            observation_date=date(2024, 12, 22),
            min_price=4200.0,
            max_price=4800.0,
            modal_price=4500.0,
            variety="Dasheri",
            price_unit="₹/Quintal",
        )
    )
    db_session.commit()

    return {
        "c_wheat": c_wheat,
        "c_arhar": c_arhar,
        "c_moong": c_moong,
        "c_mango": c_mango,
        "c_empty": c_empty,
        "m_azadpur": m_azadpur,
        "m_nashik": m_nashik,
        "m_indore": m_indore,
        "m_kanpur": m_kanpur,
    }


def test_scenario1_missing_mandi_offers_nearest_location_and_resolves_followup(phase1_db, db_session):
    sid = "scen1-loc"
    res1 = query_assistant(
        AssistantQueryRequest(
            question="What is the price of Wheat?",
            language_hint="en",
            session_id=sid,
            context={"location": {"city": "New Delhi", "region": "Delhi", "latitude": 28.6139, "longitude": 77.2090}},
        ),
        db_session,
    )
    assert res1.clarification_needed is True
    assert "Azadpur" in res1.answer
    assert "nearest mandi" in res1.answer.lower()

    # User confirms the offered nearest mandi
    res2 = query_assistant(
        AssistantQueryRequest(question="yes", language_hint="en", session_id=sid),
        db_session,
    )
    assert res2.clarification_needed is False
    assert res2.market_name == "Azadpur"
    assert res2.data["modal_price"] == 2640.0


def test_scenario2_and_5_existing_mandi_matches_db_and_discloses_historical_date(phase1_db, db_session):
    res_en = query_assistant(
        AssistantQueryRequest(question="What is the price of Arhar in Indore today?", language_hint="en"),
        db_session,
    )
    assert res_en.intent == "LATEST_PRICE"
    assert res_en.response_language == "en"
    assert "9,100" in res_en.answer
    assert "20-12-2024" in res_en.answer
    assert "historical" in res_en.answer.lower()
    assert "not available" in res_en.answer.lower()

    res_hi = query_assistant(
        AssistantQueryRequest(question="आज इंदौर में मूंग का भाव क्या है?", language_hint="hi"),
        db_session,
    )
    assert res_hi.intent == "LATEST_PRICE"
    assert res_hi.response_language == "hi"
    assert "7,500" in res_hi.answer
    assert "21-12-2024" in res_hi.answer
    assert "ऐतिहासिक" in res_hi.answer


def test_scenario3_nonexistent_mandi_returns_unavailable(phase1_db, db_session):
    for q, lang in [
        ("What is the price of Wheat in Patna?", "en"),
        ("पटना मंडी में गेहूँ का भाव क्या है?", "hi"),
    ]:
        res = query_assistant(AssistantQueryRequest(question=q, language_hint=lang), db_session)
        assert res.clarification_needed is False
        assert res.data == {}
        assert "Patna" in res.answer or "पटना" in res.answer
        assert "not available" in res.answer.lower() or "उपलब्ध नहीं" in res.answer


def test_scenario4_unavailable_crop_or_variety_never_invents_price(phase1_db, db_session):
    # First ask Wheat to populate session context, then ask unavailable crop Cotton -> must NOT bleed Wheat!
    sid = "scen4-bleed"
    query_assistant(
        AssistantQueryRequest(question="What is the price of Wheat in Azadpur?", language_hint="en", session_id=sid),
        db_session,
    )
    res_crop = query_assistant(
        AssistantQueryRequest(question="What is the price of Cotton?", language_hint="en", session_id=sid),
        db_session,
    )
    assert res_crop.intent == "UNAVAILABLE_DATA"
    assert "Cotton" in res_crop.answer
    assert "2,640" not in res_crop.answer

    # Unavailable variety in English & Hindi
    res_var_en = query_assistant(
        AssistantQueryRequest(question="What is the price of Alphonso Mango in Kanpur?", language_hint="en"),
        db_session,
    )
    assert res_var_en.intent == "UNAVAILABLE_DATA"
    assert "Alphonso" in res_var_en.answer
    assert "Dasheri" in res_var_en.answer

    res_var_hi = query_assistant(
        AssistantQueryRequest(question="कानपुर में अल्फांसो आम का भाव क्या है?", language_hint="hi"),
        db_session,
    )
    assert res_var_hi.intent == "UNAVAILABLE_DATA"
    assert "उपलब्ध नहीं" in res_var_hi.answer


def test_scenario6_forecast_insufficient_history_never_fabricates(phase1_db, db_session):
    # Only 15 records seeded for Wheat in Azadpur (< 40 minimum)
    res_en = query_assistant(
        AssistantQueryRequest(question="What is the 7 day forecast for Wheat in Azadpur?", language_hint="en"),
        db_session,
    )
    assert res_en.intent == "PRICE_FORECAST"
    assert "insufficient" in res_en.answer.lower()
    assert "predicted_price" not in res_en.data

    res_hi = query_assistant(
        AssistantQueryRequest(question="आजादपुर में गेहूँ का 7 दिन का पूर्वानुमान बताओ", language_hint="hi"),
        db_session,
    )
    assert res_hi.intent == "PRICE_FORECAST"
    assert "पर्याप्त" in res_hi.answer or "उपलब्ध नहीं" in res_hi.answer


def test_scenario7_unrelated_question_stays_in_scope(phase1_db, db_session):
    for q, lang in [
        ("What is the price of petrol today?", "en"),
        ("क्रिकेट मैच किसने जीता?", "hi"),
    ]:
        res = query_assistant(AssistantQueryRequest(question=q, language_hint=lang), db_session)
        assert res.intent == "UNSUPPORTED"
        assert res.data == {}


def test_scenario8_followup_and_anomaly_risk_service_call(phase1_db, db_session):
    sid = "scen8-followup"
    r1 = query_assistant(
        AssistantQueryRequest(question="What is the price of Wheat in Azadpur?", language_hint="en", session_id=sid),
        db_session,
    )
    assert r1.crop_name.startswith("Wheat")
    assert r1.market_name == "Azadpur"

    # Follow-up switching only mandi (including Nashik spelling!) without repeating "and"
    r2 = query_assistant(
        AssistantQueryRequest(question="in Nashik?", language_hint="en", session_id=sid),
        db_session,
    )
    assert r2.intent == "LATEST_PRICE"
    assert r2.crop_name.startswith("Wheat")
    assert r2.market_name == "Nashik"
    assert r2.data["modal_price"] == 2650.0

    # Follow-up checking anomaly & risk (verifies evaluate_market_risk fix!)
    r3 = query_assistant(
        AssistantQueryRequest(question="Is there any price risk or anomaly?", language_hint="en", session_id=sid),
        db_session,
    )
    assert r3.intent == "ANOMALY_RISK"
    assert r3.market_name == "Nashik"
    assert "risk_level" in r3.data


def test_dashboard_filter_coverage_valid_and_empty_crops(phase1_db, db_session):
    crops = crop_service.get_all_crops(db_session)
    assert len(crops) == 5

    # Active crop filters return only valid mandis with records (ordered by state asc, name asc)
    wheat_markets = market_service.get_all_markets(db_session, crop_id=phase1_db["c_wheat"].id)
    assert [m.name for m in wheat_markets] == ["Nashik", "Azadpur"]

    arhar_markets = market_service.get_all_markets(db_session, crop_id=phase1_db["c_arhar"].id)
    assert [m.name for m in arhar_markets] == ["Indore"]

    # Valid crop + mandi returns genuine chronological trend points
    arhar_trends = get_price_trends(
        crop_id=phase1_db["c_arhar"].id,
        market_id=phase1_db["m_indore"].id,
        variety=None,
        start_date=None,
        end_date=None,
        db=db_session,
    )
    assert arhar_trends.total_data_points == 1
    assert arhar_trends.trends[0].modal_price == 9100.0

    # Empty crop returns 0 valid markets and clean empty responses (no fabricated stats)
    empty_markets = market_service.get_all_markets(db_session, crop_id=phase1_db["c_empty"].id)
    assert empty_markets == []
    empty_trends = get_price_trends(
        crop_id=phase1_db["c_empty"].id,
        market_id=None,
        variety=None,
        start_date=None,
        end_date=None,
        db=db_session,
    )
    assert empty_trends.total_data_points == 0
    assert empty_trends.trends == []

    cmp_res = MarketOpportunityScoringEngine(db_session).compare_markets(crop_id=phase1_db["c_empty"].id)
    assert cmp_res.compared_markets_count == 0
    assert cmp_res.recommendations == []
