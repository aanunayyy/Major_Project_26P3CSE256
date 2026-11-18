from datetime import date, timedelta
import pytest

from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.schemas.assistant import AssistantQueryRequest
from app.routers.assistant import query_assistant


@pytest.fixture
def seeded_assistant_db(db_session):
    """Seed sample crops, mandis, and genuine price records for voice assistant tests."""
    c_wheat = Crop(name="Wheat", hindi_name="गेहूं", category="Cereal")
    c_onion = Crop(name="Onion", hindi_name="प्याज", category="Vegetable")
    c_tomato = Crop(name="Tomato", hindi_name="टमाटर", category="Vegetable")
    db_session.add_all([c_wheat, c_onion, c_tomato])
    db_session.commit()

    m_delhi = Market(name="Azadpur", state="Delhi", district="North Delhi", latitude=28.7166, longitude=77.1722)
    m_nasik = Market(name="Nasik", state="Maharashtra", district="Nashik", latitude=19.9975, longitude=73.7898)
    m_jaipur = Market(name="Jaipur", state="Rajasthan", district="Jaipur", latitude=26.8322, longitude=75.7610)
    db_session.add_all([m_delhi, m_nasik, m_jaipur])
    db_session.commit()

    base_date = date.today() - timedelta(days=10)

    # Seed Wheat records in Delhi (trend rising: 2200 -> 2400)
    db_session.add(PriceRecord(crop_id=c_wheat.id, market_id=m_delhi.id, observation_date=base_date, min_price=2100, max_price=2300, modal_price=2200, price_unit="₹/Quintal"))
    db_session.add(PriceRecord(crop_id=c_wheat.id, market_id=m_delhi.id, observation_date=base_date + timedelta(days=7), min_price=2300, max_price=2500, modal_price=2400, price_unit="₹/Quintal"))

    # Seed Wheat in Jaipur (lower price: 2150)
    db_session.add(PriceRecord(crop_id=c_wheat.id, market_id=m_jaipur.id, observation_date=base_date + timedelta(days=7), min_price=2050, max_price=2250, modal_price=2150, price_unit="₹/Quintal"))

    # Seed Onion records in Nasik (high price: 3200)
    db_session.add(PriceRecord(crop_id=c_onion.id, market_id=m_nasik.id, observation_date=base_date + timedelta(days=7), min_price=3000, max_price=3400, modal_price=3200, price_unit="₹/Quintal"))

    # Seed Tomato records in Delhi (high price: 4500 - highest in DB)
    db_session.add(PriceRecord(crop_id=c_tomato.id, market_id=m_delhi.id, observation_date=base_date + timedelta(days=8), min_price=4200, max_price=4800, modal_price=4500, price_unit="₹/Quintal"))

    db_session.commit()
    return {
        "c_wheat": c_wheat,
        "c_onion": c_onion,
        "c_tomato": c_tomato,
        "m_delhi": m_delhi,
        "m_nasik": m_nasik,
        "m_jaipur": m_jaipur,
    }


def test_highest_price_query_hindi(seeded_assistant_db, db_session):
    """Test 'आज किस फसल का भाव सबसे ज़्यादा है?' returns Tomato at ₹4,500 with date and unit."""
    req = AssistantQueryRequest(question="आज किस फसल का भाव सबसे ज़्यादा है?", language_hint="hi")
    res = query_assistant(req, db_session)

    assert res.intent == "HIGHEST_PRICE"
    assert res.response_language == "hi"
    assert "Tomato" in res.answer or "टमाटर" in res.answer
    assert "4,500" in res.answer or "4500" in res.answer
    assert "प्रति क्विंटल" in res.answer
    assert res.data["modal_price"] == 4500.0


def test_highest_price_query_english(seeded_assistant_db, db_session):
    """Test 'Which crop has the highest price today?' returns Tomato at ₹4,500."""
    req = AssistantQueryRequest(question="Which crop has the highest price today?", language_hint="en")
    res = query_assistant(req, db_session)

    assert res.intent == "HIGHEST_PRICE"
    assert res.response_language == "en"
    assert "Tomato" in res.answer
    assert "4,500" in res.answer
    assert "per quintal" in res.answer


def test_latest_price_query_crop_and_market(seeded_assistant_db, db_session):
    """Test 'गेहूँ का आज का भाव क्या है आजादपुर मंडी में?'"""
    req = AssistantQueryRequest(question="गेहूँ का आज का भाव क्या है आजादपुर मंडी में?", language_hint="hi")
    res = query_assistant(req, db_session)

    assert res.intent == "LATEST_PRICE"
    assert res.response_language == "hi"
    assert "2,400" in res.answer or "2400" in res.answer
    assert "Azadpur" in res.answer or "आजादपुर" in res.answer
    assert res.clarification_needed is False


def test_latest_price_query_english(seeded_assistant_db, db_session):
    """Test 'What is the latest price of Wheat?' in English."""
    req = AssistantQueryRequest(question="What is the latest price of Wheat in Azadpur?", language_hint="en")
    res = query_assistant(req, db_session)

    assert res.intent == "LATEST_PRICE"
    assert res.response_language == "en"
    assert "Wheat" in res.answer
    assert "2,400" in res.answer
    assert "Azadpur" in res.answer


def test_best_mandi_net_return_hindi(seeded_assistant_db, db_session):
    """Test 'मेरे पास 20 क्विंटल गेहूँ है, कहाँ बेचने पर ज़्यादा कमाई हो सकती है?'"""
    req = AssistantQueryRequest(
        question="मेरे पास 20 क्विंटल गेहूँ है, कहाँ बेचने पर ज़्यादा कमाई हो सकती है?",
        language_hint="hi"
    )
    res = query_assistant(req, db_session)

    assert res.intent == "BEST_MANDI"
    assert res.response_language == "hi"
    assert "20 क्विंटल" in res.answer or "20" in res.answer
    assert "शुद्ध कमाई" in res.answer
    assert "Azadpur" in res.answer or "आजादपुर" in res.answer
    assert res.data["quantity"] == 20.0
    assert res.data["net_return"] > 0


def test_missing_crop_clarification(seeded_assistant_db, db_session):
    """Test that asking 'कहाँ बेचना अच्छा रहेगा?' without naming a crop prompts clarification."""
    req = AssistantQueryRequest(question="कहाँ बेचना अच्छा रहेगा?", language_hint="hi")
    res = query_assistant(req, db_session)

    assert res.clarification_needed is True
    assert "फसल" in res.answer.lower() or "crop" in res.answer.lower()


def test_price_trend_query(seeded_assistant_db, db_session):
    """Test 'पिछले दिनों में आजादपुर में गेहूँ के भाव बढ़े हैं या घटे हैं?'"""
    req = AssistantQueryRequest(question="पिछले दिनों में आजादपुर में गेहूँ के भाव बढ़े हैं या घटे हैं?", language_hint="hi")
    res = query_assistant(req, db_session)

    assert res.intent == "PRICE_TREND"
    assert res.response_language == "hi"
    assert "बढ़त" in res.answer or "तेजी" in res.answer or "बदलकर" in res.answer
    assert res.data["change"] == 200.0  # 2400 - 2200 in Azadpur


def test_price_forecast_no_model_saved(seeded_assistant_db, db_session):
    """Test forecast query when no pipeline is trained yet returns honest message without hallucinating numbers."""
    req = AssistantQueryRequest(question="गेहूँ का 7 दिन का पूर्वानुमान क्या है?", language_hint="hi")
    res = query_assistant(req, db_session)

    assert res.intent == "PRICE_FORECAST"
    assert "प्रशिक्षित" in res.answer or "मॉडल" in res.answer or "saved" in res.answer.lower()


def test_unsupported_question_handled_honestly(seeded_assistant_db, db_session):
    """Test out-of-scope question like 'Who won the cricket match?'"""
    req = AssistantQueryRequest(question="Who won the cricket match today?", language_hint="en")
    res = query_assistant(req, db_session)

    assert res.intent == "UNSUPPORTED"
    assert "APMC mandi" in res.answer or "mandi" in res.answer.lower()


def test_multi_turn_conversation_context(seeded_assistant_db, db_session):
    """Test multi-turn context: user asks about wheat, then follow-up 'और नासिक मंडी में?' retains wheat context."""
    # Turn 1: Ask about Wheat
    req1 = AssistantQueryRequest(question="गेहूँ का भाव क्या है?", language_hint="hi")
    res1 = query_assistant(req1, db_session)
    session_id = res1.session_id

    # Turn 2: Follow-up specifying another mandi without repeating crop name
    req2 = AssistantQueryRequest(
        question="और जयपुर में?",
        session_id=session_id,
        language_hint="hi"
    )
    res2 = query_assistant(req2, db_session)

    # Retains crop Wheat and resolves market Jaipur!
    assert res2.intent == "LATEST_PRICE"
    assert res2.crop_name == "Wheat"
    assert "Jaipur" in res2.answer or "जयपुर" in res2.answer
    assert "2,150" in res2.answer or "2150" in res2.answer


def test_core_prompt_questions_hindi(seeded_assistant_db, db_session):
    """Verify all 4 core Phase 7 prompt questions in Hindi."""
    # 1. Highest price
    res1 = query_assistant(AssistantQueryRequest(question="आज किस फसल का भाव सबसे ज़्यादा है?", language_hint="hi"), db_session)
    assert res1.intent == "HIGHEST_PRICE"
    assert res1.clarification_needed is False

    # 2. Latest price
    res2 = query_assistant(AssistantQueryRequest(question="गेहूँ का सबसे नया उपलब्ध भाव क्या है?", language_hint="hi"), db_session)
    assert res2.intent == "LATEST_PRICE"
    assert res2.clarification_needed is False
    assert "Wheat" in res2.crop_name or "गेहूं" in res2.answer

    # 3. Best mandi
    res3 = query_assistant(AssistantQueryRequest(question="गेहूँ बेचने के लिए कौन सी मंडी बेहतर है?", language_hint="hi"), db_session)
    assert res3.intent == "BEST_MANDI"
    assert res3.clarification_needed is False

    # 4. Price trend
    res4 = query_assistant(AssistantQueryRequest(question="पिछले सात दिनों में प्याज़ के भाव कैसे बदले हैं?", language_hint="hi"), db_session)
    assert res4.intent == "PRICE_TREND"
    assert res4.clarification_needed is False


def test_core_prompt_questions_english(seeded_assistant_db, db_session):
    """Verify all 4 core Phase 7 prompt questions in English."""
    # 1. Highest price
    res1 = query_assistant(AssistantQueryRequest(question="Which crop has the highest available price?", language_hint="en"), db_session)
    assert res1.intent == "HIGHEST_PRICE"
    assert res1.clarification_needed is False

    # 2. Latest price
    res2 = query_assistant(AssistantQueryRequest(question="What is the latest available wheat price?", language_hint="en"), db_session)
    assert res2.intent == "LATEST_PRICE"
    assert res2.clarification_needed is False
    assert "Wheat" in res2.crop_name

    # 3. Best mandi
    res3 = query_assistant(AssistantQueryRequest(question="Which mandi offers the best estimated return for wheat?", language_hint="en"), db_session)
    assert res3.intent == "BEST_MANDI"
    assert res3.clarification_needed is False

    # 4. Price trend
    res4 = query_assistant(AssistantQueryRequest(question="Have onion prices changed over the last seven days?", language_hint="en"), db_session)
    assert res4.intent == "PRICE_TREND"
    assert res4.clarification_needed is False

