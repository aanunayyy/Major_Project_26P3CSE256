import re
import uuid
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, Tuple, List
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.schemas.assistant import AssistantQueryRequest, AssistantQueryResponse
from app.services.opportunity_service import MarketOpportunityScoringEngine
from app.services.forecast_service import MandiPriceForecastingService
from app.services.anomaly_service import PriceAnomalyDetectionService
from app.services.risk_service import MarketRiskAnalysisService
from app.services.transport_service import calculate_haversine_distance

logger = logging.getLogger(__name__)

# In-memory session store for multi-turn conversation context
_SESSION_STORE: Dict[str, Dict[str, Any]] = {}
SESSION_TTL_MINUTES = 30


def _clean_expired_sessions():
    now = datetime.now(timezone.utc)
    expired = [
        sid for sid, data in _SESSION_STORE.items()
        if (now - data.get("updated_at", now)).total_seconds() > (SESSION_TTL_MINUTES * 60)
    ]
    for sid in expired:
        _SESSION_STORE.pop(sid, None)


# Commodity alias dictionary mapping synonyms, transliterations, and Hindi terms to canonical crop names
CROP_ALIASES: Dict[str, List[str]] = {
    "Wheat": ["wheat", "gehu", "gehun", "gahu", "गेहूं", "गेहूँ", "गहू"],
    "Rice": ["rice", "paddy", "chawal", "dhan", "चावल", "धान"],
    "Tomato": ["tomato", "tamatar", "टमाटर"],
    "Potato": ["potato", "aloo", "alu", "batata", "आलू", "बटाटा"],
    "Onion": ["onion", "pyaz", "pyaaj", "kanda", "प्याज", "प्याज़", "कांदा"],
    "Mustard": ["mustard", "sarson", "rai", "sarso", "सरसों", "राई"],
    "Soybean": ["soybean", "soya", "sojabean", "सोयाबीन", "सोया"],
    "Cotton": ["cotton", "kapas", "ruiee", "कपास", "रूई"],
    "Maize": ["maize", "corn", "makka", "bhutta", "मक्का", "भुट्टा"],
    "Gram": ["gram", "chana", "चना", "छोले"],
}

# Mandi alias dictionary mapping common names, districts, and Hindi terms
MARKET_ALIASES: Dict[str, List[str]] = {
    "Azadpur": ["azadpur", "आजादपुर", "आज़ादपुर", "delhi", "दिल्ली"],
    "Nasik": ["nasik", "nashik", "नासिक", "नाशिक"],
    "Vashi": ["vashi", "वाशी", "mumbai", "मुंबई", "नवी मुंबई", "navi mumbai"],
    "Jaipur": ["jaipur", "जयपुर"],
    "Lasalgaon": ["lasalgaon", "लासलगांव", "लासलगाव"],
    "Indore": ["indore", "इंदौर", "इन्दौर"],
    "Karnal": ["karnal", "करनाल"],
    "Agra": ["agra", "आगरा"],
    "Khanna": ["khanna", "खन्ना"],
    "Rajkot": ["rajkot", "राजकोट"],
    "Surat": ["surat", "सूरत"],
    "Pune": ["pune", "पुणे"],
    "Kota": ["kota", "कोटा"],
    "Ahmedabad": ["ahmedabad", "अहमदाबाद"],
    "Nagpur": ["nagpur", "नागपुर"],
    "Bhopal": ["bhopal", "भोपाल"],
    "Gwalior": ["gwalior", "ग्वालियर"],
}


class AgriculturalVoiceAssistantService:
    """
    Core conversational intelligence service for KisanDrishti Voice Assistant.
    Parses natural language Hindi and English speech, resolves agricultural intents,
    and queries verified backend database and ML services without hallucinations.
    """

    def __init__(self, db: Session):
        self.db = db
        self.opportunity_engine = MarketOpportunityScoringEngine(db)
        self.forecast_service = MandiPriceForecastingService(db)
        self.anomaly_service = PriceAnomalyDetectionService(db)
        self.risk_service = MarketRiskAnalysisService(db)

    def _has_crop_in_text(self, text: str) -> bool:
        lower = text.lower()
        for canonical, aliases in CROP_ALIASES.items():
            for alias in aliases:
                pattern = r"(?:^|\s|[^\w])" + re.escape(alias) + r"(?:$|\s|[^\w])"
                if re.search(pattern, lower, re.IGNORECASE):
                    return True
        db_crops = self.db.query(Crop.name, Crop.hindi_name).all()
        for c_name, h_name in db_crops:
            if c_name.lower() in lower or (h_name and h_name.lower() in lower):
                return True
        return False

    def _has_market_in_text(self, text: str) -> bool:
        lower = text.lower()
        for canonical, aliases in MARKET_ALIASES.items():
            for alias in aliases:
                pattern = r"(?:^|\s|[^\w])" + re.escape(alias) + r"(?:$|\s|[^\w])"
                if re.search(pattern, lower, re.IGNORECASE):
                    return True
        db_markets = self.db.query(Market.name, Market.district, Market.state).all()
        for m_name, dist, st in db_markets:
            if m_name.lower() in lower or dist.lower() in lower or (len(st) > 4 and st.lower() in lower):
                return True
        return False

    def _find_nearest_market(self, crop_id: Optional[int], location: Optional[Dict[str, Any]]) -> Optional[Market]:
        if not location:
            return None
        lat = location.get("latitude")
        lon = location.get("longitude")
        city = (location.get("city") or "").lower().strip()
        region = (location.get("region") or "").lower().strip()

        query = self.db.query(Market)
        if crop_id:
            query = query.join(PriceRecord, PriceRecord.market_id == Market.id).filter(PriceRecord.crop_id == crop_id).distinct()
        candidate_markets = query.all()
        if not candidate_markets:
            return None

        # 1. Coordinate Haversine distance match
        if lat is not None and lon is not None:
            best_m = None
            min_dist = float("inf")
            for m in candidate_markets:
                if m.latitude is not None and m.longitude is not None:
                    d = calculate_haversine_distance(lat, lon, m.latitude, m.longitude)
                    if d < min_dist:
                        min_dist = d
                        best_m = m
            if best_m:
                return best_m

        # 2. String match against city, district, or state
        if city:
            for m in candidate_markets:
                if city in m.name.lower() or city in m.district.lower() or city in m.state.lower():
                    return m
        if region:
            for m in candidate_markets:
                if region in m.state.lower() or m.state.lower() in region or region in m.district.lower():
                    return m

        return candidate_markets[0]

    def process_query(self, req: AssistantQueryRequest) -> AssistantQueryResponse:
        _clean_expired_sessions()
        session_id = req.session_id or str(uuid.uuid4())
        session_data = _SESSION_STORE.setdefault(session_id, {
            "context": {},
            "updated_at": datetime.now(timezone.utc)
        })
        context = session_data.get("context", {})

        # Merge client-provided context if present
        if req.context:
            context.update(req.context)

        raw_query = req.question.strip()
        lang = self._detect_language(raw_query, req.language_hint)
        user_location = context.get("location")

        has_explicit_crop = self._has_crop_in_text(raw_query)
        has_explicit_market = self._has_market_in_text(raw_query)
        is_near_me = any(w in raw_query.lower() for w in [
            "near me", "nearest", "पास की", "पास के", "नजदीक", "नज़दीक", "स्थानीय", "my location", "मेरे पास", "मेरे नजदीक"
        ])
        is_elliptical = any(raw_query.lower().strip().startswith(prefix) for prefix in ["और ", "and ", "what about", "how about", "aur "])

        # Multi-turn clarification answering logic:
        # If user is answering a pending clarification for a mandi (e.g. user just said "Azadpur" or "near me")
        if context.get("pending_clarification") == "mandi" and (has_explicit_market or is_near_me):
            extracted_crop = context.get("last_crop_name")
            crop_obj = self.db.query(Crop).filter(Crop.id == context.get("last_crop_id")).first() if context.get("last_crop_id") else None
            if is_near_me:
                market_obj = self._find_nearest_market(crop_obj.id if crop_obj else None, user_location)
                extracted_market = market_obj.name if market_obj else None
            else:
                extracted_market, market_obj = self._resolve_market(raw_query, {})
            context.pop("pending_clarification", None)
            intent = context.get("last_intent", "LATEST_PRICE")
            quantity = self._resolve_quantity(raw_query, context)
            horizon = self._resolve_horizon(raw_query)
        elif is_elliptical and has_explicit_crop and not has_explicit_market:
            # Elliptical follow-up: e.g. "What about Potato?" retains previous market!
            extracted_crop, crop_obj = self._resolve_crop(raw_query, {})
            market_obj = self.db.query(Market).filter(Market.id == context.get("last_market_id")).first() if context.get("last_market_id") else None
            extracted_market = market_obj.name if market_obj else None
            intent = context.get("last_intent", "LATEST_PRICE")
            quantity = self._resolve_quantity(raw_query, context)
            horizon = self._resolve_horizon(raw_query)
        else:
            # Standard resolution
            # If the query explicitly asks about a crop without mentioning a market, do NOT inherit stale market unless elliptical!
            market_context = context if (is_elliptical or not has_explicit_crop) else {}
            extracted_crop, crop_obj = self._resolve_crop(raw_query, context)
            extracted_market, market_obj = self._resolve_market(raw_query, market_context)
            quantity = self._resolve_quantity(raw_query, context)
            horizon = self._resolve_horizon(raw_query)
            intent = self._classify_intent(raw_query, context, crop_obj, market_obj)

        # 3. Intent Routing & Real Execution
        if intent == "HIGHEST_PRICE":
            resp = self._handle_highest_price(lang, crop_obj, is_near_me=is_near_me, user_location=user_location)
        elif intent == "BEST_MANDI":
            resp = self._handle_best_mandi(lang, crop_obj, market_obj, quantity, user_location=user_location, is_near_me=is_near_me)
        elif intent == "PRICE_FORECAST":
            resp = self._handle_forecast(lang, crop_obj, market_obj, horizon, user_location=user_location, is_near_me=is_near_me)
        elif intent == "PRICE_TREND":
            resp = self._handle_price_trend(lang, crop_obj, market_obj)
        elif intent == "ANOMALY_RISK":
            resp = self._handle_anomaly_risk(lang, crop_obj, market_obj)
        elif intent == "LATEST_PRICE":
            resp = self._handle_latest_price(
                lang,
                crop_obj,
                market_obj if (has_explicit_market or is_elliptical) else None,
                raw_query=raw_query,
                user_location=user_location,
                is_near_me=is_near_me,
            )
        else:
            resp = self._handle_unsupported(lang, raw_query)

        # Update session memory
        if crop_obj:
            context["last_crop_id"] = crop_obj.id
            context["last_crop_name"] = crop_obj.name
        if market_obj and not resp.clarification_needed:
            context["last_market_id"] = market_obj.id
            context["last_market_name"] = market_obj.name
        if quantity:
            context["last_quantity"] = quantity
        context["last_intent"] = intent

        if resp.clarification_needed and crop_obj:
            context["pending_clarification"] = "mandi"
            context["last_crop_id"] = crop_obj.id
            context["last_crop_name"] = crop_obj.name

        session_data["updated_at"] = datetime.now(timezone.utc)
        resp.session_id = session_id
        return resp

    def _detect_language(self, text: str, hint: Optional[str]) -> str:
        if hint in ("hi", "en"):
            return hint
        if re.search(r"[\u0900-\u097F]", text):
            return "hi"
        hindi_keywords = ["bhav", "kya", "mandi", "kahan", "kaun", "zyada", "bechna", "kitna", "daam"]
        lower = text.lower()
        if any(w in lower for w in hindi_keywords):
            return "hi"
        return "en"

    def _resolve_crop(self, text: str, context: Dict[str, Any]) -> Tuple[Optional[str], Optional[Crop]]:
        lower = text.lower()
        # Direct match against crop aliases
        for canonical, aliases in CROP_ALIASES.items():
            for alias in aliases:
                pattern = r"(?:^|\s|[^\w])" + re.escape(alias) + r"(?:$|\s|[^\w])"
                if re.search(pattern, lower, re.IGNORECASE):
                    crop = self.db.query(Crop).filter(Crop.name.ilike(f"%{canonical}%")).first()
                    if crop:
                        return canonical, crop

        db_crops = self.db.query(Crop).all()
        for c in db_crops:
            if c.name.lower() in lower or (c.hindi_name and c.hindi_name.lower() in lower):
                return c.name, c

        # Contextual carry-over from conversation memory
        if "last_crop_id" in context:
            c = self.db.query(Crop).filter(Crop.id == context["last_crop_id"]).first()
            if c:
                return c.name, c

        return None, None

    def _resolve_market(self, text: str, context: Dict[str, Any]) -> Tuple[Optional[str], Optional[Market]]:
        lower = text.lower()
        for canonical, aliases in MARKET_ALIASES.items():
            for alias in aliases:
                pattern = r"(?:^|\s|[^\w])" + re.escape(alias) + r"(?:$|\s|[^\w])"
                if re.search(pattern, lower, re.IGNORECASE):
                    market = self.db.query(Market).filter(Market.name.ilike(f"%{canonical}%")).first()
                    if market:
                        return canonical, market

        db_markets = self.db.query(Market).all()
        for m in db_markets:
            if m.name.lower() in lower or m.district.lower() in lower:
                return m.name, m

        if "last_market_id" in context:
            m = self.db.query(Market).filter(Market.id == context["last_market_id"]).first()
            if m:
                return m.name, m

        return None, None

    def _resolve_quantity(self, text: str, context: Dict[str, Any]) -> float:
        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:quintal|qtl|क्विंटल|क्विंतल|कविंटल)", text, re.IGNORECASE)
        if m:
            return float(m.group(1))

        m_ton = re.search(r"(\d+(?:\.\d+)?)\s*(?:ton|tonne|टन)", text, re.IGNORECASE)
        if m_ton:
            return float(m_ton.group(1)) * 10.0

        m_num = re.search(r"(\d+(?:\.\d+)?)\s*(?:की|के|for)?\s*(?:बिक्री|बेचना|sell|quantity)", text, re.IGNORECASE)
        if m_num:
            return float(m_num.group(1))

        if "last_quantity" in context:
            return float(context["last_quantity"])

        return 15.0

    def _resolve_horizon(self, text: str) -> int:
        m = re.search(r"(\d+)\s*(?:day|days|din|दिन|हफ्ते|week)", text, re.IGNORECASE)
        if m:
            val = int(m.group(1))
            if "week" in text.lower() or "हफ्ते" in text:
                return val * 7
            return val
        if "next week" in text.lower() or "अगले हफ्ते" in text:
            return 7
        return 7

    def _classify_intent(
        self,
        text: str,
        context: Dict[str, Any],
        crop_obj: Optional[Crop],
        market_obj: Optional[Market],
    ) -> str:
        lower = text.lower()

        # Highest price intent
        if any(w in lower for w in [
            "highest", "maximum", "sabse zyada", "sabse jyada", "sabse mahenga",
            "सबसे ज्यादा", "सबसे ज़्यादा", "अधिकतम", "सबसे महंगा", "सर्वोच्च", "टॉप भाव"
        ]):
            return "HIGHEST_PRICE"

        # Best mandi / net return intent
        if any(w in lower for w in [
            "best mandi", "better market", "net return", "where to sell", "highest earning",
            "kahan beche", "zyada kamai", "behtar", "बेहतर", "कहाँ बेचना", "कहाँ बेचें",
            "ज्यादा कमाई", "अधिक लाभ", "तुलना", "compare", "शुद्ध कमाई", "कहाँ बेचने पर",
            "best estimated return", "offers the best", "which mandi", "best market", "selling opportunity",
            "कहाँ बेचना बेहतर", "कौन सी मंडी बेहतर", "कहाँ बेचना अच्छा", "बेचने के लिए कौन सी मंडी", "बेहतर है"
        ]):
            return "BEST_MANDI"

        # Price forecast intent
        if any(w in lower for w in [
            "forecast", "prediction", "future", "upcoming", "aage", "bhavishya",
            "aane wale", "anuman", "अनुमान", "पूर्वानुमान", "भविष्य", "आने वाले", "अगले हफ्ते"
        ]):
            return "PRICE_FORECAST"

        # Anomaly & risk intent
        if any(w in lower for w in [
            "anomaly", "risk", "unusual", "spike", "drop", "sudden", "achanak",
            "jokhim", "kharab", "अचानक", "जोखिम", "विसंगति", "असामान्य", "गिरावट क्यों", "उछाल"
        ]):
            return "ANOMALY_RISK"

        # Price trend intent
        if any(w in lower for w in [
            "trend", "increased", "decreased", "growth", "badha", "ghata", "rujhan",
            "बढ़े", "घटे", "बढ़ा", "घटा", "रुझान", "उतार-चढ़ाव", "गिरावट", "तेजी", "पिछले",
            "changed", "change over", "prices changed", "बदले", "बदलाव", "कैसे बदले", "over the last", "बदले हैं"
        ]):
            return "PRICE_TREND"

        # Latest price intent requires explicit price-related vocabulary (not just "today")
        if any(w in lower for w in [
            "price", "prices", "rate", "rates", "bhav", "daam", "kitna",
            "भाव", "दाम", "दर", "ताजा भाव", "ताज़ा भाव", "today's price", "todays price",
            "का भाव", "के भाव", "भाव क्या", "उपलब्ध भाव", "नया उपलब्ध भाव", "available price", "latest available"
        ]) or (crop_obj and any(w in lower for w in ["what is", "क्या है", "कितना है", "बताओ", "tell me"])):
            return "LATEST_PRICE"

        # Elliptical Follow-Up Intent Inheritance (e.g. "और जयपुर में?", "and in Jaipur?", "what about Onion?")
        if context.get("last_intent"):
            if any(lower.startswith(prefix) for prefix in ["और ", "and ", "what about", "how about"]) or (market_obj and not crop_obj):
                return context["last_intent"]

        return "UNSUPPORTED"

    # ------------------ Intent Handlers ------------------

    def _handle_highest_price(
        self,
        lang: str,
        crop: Optional[Crop],
        is_near_me: bool = False,
        user_location: Optional[Dict[str, Any]] = None,
    ) -> AssistantQueryResponse:
        query = (
            self.db.query(PriceRecord, Crop.name.label("crop_name"), Market.name.label("market_name"), Market.state.label("market_state"))
            .join(Crop, PriceRecord.crop_id == Crop.id)
            .join(Market, PriceRecord.market_id == Market.id)
        )
        if crop:
            query = query.filter(PriceRecord.crop_id == crop.id)

        if is_near_me and user_location:
            loc_region = (user_location.get("region") or user_location.get("city") or "").lower()
            if loc_region:
                loc_query = query.filter(
                    (Market.state.ilike(f"%{loc_region}%")) | (Market.district.ilike(f"%{loc_region}%"))
                )
                if loc_query.count() > 0:
                    query = loc_query

        record = query.order_by(desc(PriceRecord.modal_price)).first()
        if not record:
            ans = (
                "डेटाबेस में अभी कोई मूल्य रिकॉर्ड उपलब्ध नहीं है।"
                if lang == "hi"
                else "No price observations are currently recorded in the database."
            )
            return AssistantQueryResponse(
                intent="HIGHEST_PRICE",
                answer=ans,
                response_language=lang,
                clarification_needed=False,
            )

        pr, c_name, m_name, m_state = record
        dt_str = pr.observation_date.strftime("%d-%m-%Y")

        if lang == "hi":
            answer = (
                f"डेटाबेस में दर्ज रिकॉर्ड के अनुसार, सबसे अधिक भाव {c_name} का "
                f"{m_name} मंडी ({m_state}) में ₹{int(pr.modal_price):,} प्रति क्विंटल दर्ज हुआ था। "
                f"यह जानकारी {dt_str} के नीलामी सौदे पर आधारित है।"
            )
            follow_up = f"क्या आप {c_name} के लिए अन्य नजदीकी मंडियों की तुलना देखना चाहते हैं?"
        else:
            answer = (
                f"According to verified records, the highest modal price recorded is for {c_name} at "
                f"{m_name} mandi ({m_state}) at ₹{int(pr.modal_price):,} per quintal, observed on {dt_str}."
            )
            follow_up = f"Would you like to compare transport costs for {c_name} across other mandis?"

        return AssistantQueryResponse(
            intent="HIGHEST_PRICE",
            answer=answer,
            response_language=lang,
            crop_name=c_name,
            market_name=m_name,
            data={
                "crop": c_name,
                "market": m_name,
                "modal_price": pr.modal_price,
                "unit": pr.price_unit,
                "date": dt_str,
            },
            follow_up_prompt=follow_up,
            clarification_needed=False,
        )

    def _handle_latest_price(
        self,
        lang: str,
        crop: Optional[Crop],
        market: Optional[Market],
        raw_query: str = "",
        user_location: Optional[Dict[str, Any]] = None,
        is_near_me: bool = False,
    ) -> AssistantQueryResponse:
        if not crop:
            ans = (
                "कृपया बताएं कि आप किस फसल (जैसे गेहूँ, धान, प्याज, टमाटर आदि) का ताजा भाव जानना चाहते हैं?"
                if lang == "hi"
                else "Please specify which commodity (e.g. Wheat, Rice, Onion, Tomato) you would like to check the price for."
            )
            return AssistantQueryResponse(
                intent="LATEST_PRICE",
                answer=ans,
                response_language=lang,
                clarification_needed=True,
            )

        # Check if user asked explicitly about "near me"
        if is_near_me and not market and user_location:
            market = self._find_nearest_market(crop.id, user_location)

        # Mandatory clarification check:
        # If no market is specified AND query is not asking for platform-wide available/latest available
        is_asking_available_general = any(w in raw_query.lower() for w in [
            "available", "uplabdh", "उपलब्ध", "overall", "across"
        ])
        if not market and not is_asking_available_general:
            loc_name = user_location.get("city") or user_location.get("region") if user_location else None
            nearest_m = self._find_nearest_market(crop.id, user_location) if user_location else None
            if loc_name and nearest_m:
                if lang == "hi":
                    ans = f"आप {crop.name} का भाव अपनी नजदीकी {nearest_m.name} मंडी ({nearest_m.state}) में देखना चाहते हैं, या किसी अन्य विशिष्ट मंडी (जैसे आजादपुर, करनाल, कोटा) का?"
                else:
                    ans = f"Would you like the {crop.name} price in your nearest mandi ({nearest_m.name}, {nearest_m.state}), or a specific mandi (e.g., Azadpur, Karnal, Kota)?"
            else:
                if lang == "hi":
                    ans = f"आप किस मंडी (जैसे आजादपुर, करनाल, कोटा, नासिक) के लिए {crop.name} का भाव जानना चाहते हैं?"
                else:
                    ans = f"Which mandi would you like to check the {crop.name} price for? (e.g., Azadpur, Karnal, Kota, Nasik)"

            return AssistantQueryResponse(
                intent="LATEST_PRICE",
                answer=ans,
                response_language=lang,
                crop_name=crop.name,
                clarification_needed=True,
            )

        query = (
            self.db.query(PriceRecord, Market.name.label("market_name"), Market.state.label("market_state"))
            .join(Market, PriceRecord.market_id == Market.id)
            .filter(PriceRecord.crop_id == crop.id)
        )
        if market:
            query = query.filter(PriceRecord.market_id == market.id)

        record = query.order_by(desc(PriceRecord.observation_date)).first()
        if not record:
            m_txt = f"{market.name} मंडी में " if market else ""
            ans = (
                f"{m_txt}{crop.name} के लिए कोई हालिया मूल्य रिकॉर्ड उपलब्ध नहीं है।"
                if lang == "hi"
                else f"No recent price observation found for {crop.name}{f' at {market.name}' if market else ''}."
            )
            return AssistantQueryResponse(
                intent="LATEST_PRICE",
                answer=ans,
                response_language=lang,
                crop_name=crop.name,
                market_name=market.name if market else None,
                clarification_needed=False,
            )

        pr, m_name, m_state = record
        dt_str = pr.observation_date.strftime("%d-%m-%Y")

        if lang == "hi":
            answer = (
                f"{m_name} मंडी ({m_state}) में {crop.name} का नवीनतम मोडल भाव ₹{int(pr.modal_price):,} प्रति क्विंटल दर्ज हुआ था। "
                f"नीलामी में न्यूनतम भाव ₹{int(pr.min_price):,} और अधिकतम भाव ₹{int(pr.max_price):,} रहा। "
                f"यह जानकारी {dt_str} के रिकॉर्ड पर आधारित है।"
            )
            follow_up = f"क्या आप जानना चाहते हैं कि {crop.name} बेचने पर किस मंडी में सबसे अधिक शुद्ध कमाई होगी?"
        else:
            answer = (
                f"At {m_name} mandi ({m_state}), the latest recorded modal price of {crop.name} is "
                f"₹{int(pr.modal_price):,} per quintal (range: ₹{int(pr.min_price):,} – ₹{int(pr.max_price):,}). "
                f"This transaction was observed on {dt_str}."
            )
            follow_up = f"Would you like to calculate net returns for selling {crop.name} across nearby mandis?"

        return AssistantQueryResponse(
            intent="LATEST_PRICE",
            answer=answer,
            response_language=lang,
            crop_name=crop.name,
            market_name=m_name,
            data={
                "crop": crop.name,
                "market": m_name,
                "modal_price": pr.modal_price,
                "min_price": pr.min_price,
                "max_price": pr.max_price,
                "date": dt_str,
            },
            follow_up_prompt=follow_up,
            clarification_needed=False,
        )

    def _handle_best_mandi(
        self,
        lang: str,
        crop: Optional[Crop],
        origin_market: Optional[Market],
        quantity: float,
        user_location: Optional[Dict[str, Any]] = None,
        is_near_me: bool = False,
    ) -> AssistantQueryResponse:
        if not crop:
            ans = (
                "कृपया बताएं कि आप किस फसल (जैसे गेहूँ, प्याज, टमाटर आदि) की बिक्री के लिए सबसे अच्छी मंडी जानना चाहते हैं?"
                if lang == "hi"
                else "Which crop would you like to compare markets and calculate net returns for?"
            )
            return AssistantQueryResponse(
                intent="BEST_MANDI",
                answer=ans,
                response_language=lang,
                clarification_needed=True,
            )

        if not origin_market and user_location:
            origin_market = self._find_nearest_market(crop.id, user_location)

        try:
            comparison = self.opportunity_engine.compare_markets(
                crop_id=crop.id,
                quantity_quintals=quantity,
                origin_market_id=origin_market.id if origin_market else None,
                cost_per_km=3.50,
                use_forecast=True,
            )
        except Exception as e:
            logger.error("Market comparison failure: %s", e)
            ans = (
                f"{crop.name} के लिए मंडी तुलना करने में असमर्थ। कृपया बाद में प्रयास करें।"
                if lang == "hi"
                else f"Unable to compare markets for {crop.name} at this moment."
            )
            return AssistantQueryResponse(intent="BEST_MANDI", answer=ans, response_language=lang)

        recs = comparison.recommendations
        if not recs:
            ans = (
                f"{crop.name} के लिए अन्य सक्रिय मंडियों के पर्याप्त भाव रिकॉर्ड नहीं मिले।"
                if lang == "hi"
                else f"Insufficient price observations found across comparative mandis for {crop.name}."
            )
            return AssistantQueryResponse(intent="BEST_MANDI", answer=ans, response_language=lang, crop_name=crop.name)

        best = recs[0]
        net_ret = int(best.estimated_net_return)
        quoted = int(best.latest_actual_price)
        freight = int(best.estimated_transport_cost)

        if lang == "hi":
            answer = (
                f"{int(quantity)} क्विंटल {crop.name} की बिक्री के लिए सबसे अनुशंसित मंडी {best.market_name} ({best.state}) है। "
                f"वहाँ का मोडल भाव ₹{quoted:,}/क्विंटल है। "
                f"अनुमानित परिवहन भाड़ा ₹{freight:,} घटाने के बाद हाथ में शुद्ध कमाई ₹{net_ret:,} प्राप्त होगी "
                f"(अवसर स्कोर: {best.opportunity_score}/100)।"
            )
            follow_up = "क्या आप परिवहन खर्च का विस्तृत आय-व्यय ब्रेकडाउन देखना चाहते हैं?"
        else:
            answer = (
                f"For {int(quantity)} quintals of {crop.name}, the top recommended destination is {best.market_name} ({best.state}). "
                f"At a quoted price of ₹{quoted:,}/qtl, estimated in-hand realization after deducting ₹{freight:,} in freight "
                f"is ₹{net_ret:,} (Opportunity Score: {best.opportunity_score}/100)."
            )
            follow_up = "Would you like an itemized breakdown of loading and transport deductions?"

        return AssistantQueryResponse(
            intent="BEST_MANDI",
            answer=answer,
            response_language=lang,
            crop_name=crop.name,
            market_name=best.market_name,
            data={
                "best_market": best.market_name,
                "gross_price": quoted,
                "freight": freight,
                "net_return": net_ret,
                "score": best.opportunity_score,
                "quantity": quantity,
            },
            follow_up_prompt=follow_up,
            clarification_needed=False,
        )

    def _handle_price_trend(self, lang: str, crop: Optional[Crop], market: Optional[Market]) -> AssistantQueryResponse:
        if not crop:
            ans = (
                "कृपया बताएं कि आप किस फसल (जैसे गेहूँ, प्याज, सरसों) के मूल्य रुझान जानना चाहते हैं?"
                if lang == "hi"
                else "Please specify which crop you want to analyze price trends for."
            )
            return AssistantQueryResponse(intent="PRICE_TREND", answer=ans, response_language=lang, clarification_needed=True)

        query = self.db.query(PriceRecord).filter(PriceRecord.crop_id == crop.id)
        if market:
            query = query.filter(PriceRecord.market_id == market.id)

        records = query.order_by(desc(PriceRecord.observation_date)).limit(20).all()
        if len(records) < 2:
            ans = (
                f"{crop.name} के लिए रुझान निकालने हेतु पर्याप्त ऐतिहासिक रिकॉर्ड उपलब्ध नहीं हैं।"
                if lang == "hi"
                else f"Insufficient historical records available to calculate trends for {crop.name}."
            )
            return AssistantQueryResponse(intent="PRICE_TREND", answer=ans, response_language=lang, crop_name=crop.name)

        # Group by date to compute consistent timeline
        date_map: Dict[Any, List[float]] = {}
        for r in records:
            date_map.setdefault(r.observation_date, []).append(r.modal_price)

        sorted_dates = sorted(date_map.keys())
        first_dt = sorted_dates[0]
        last_dt = sorted_dates[-1]
        first_p = sum(date_map[first_dt]) / len(date_map[first_dt])
        last_p = sum(date_map[last_dt]) / len(date_map[last_dt])
        diff = last_p - first_p
        start_str = first_dt.strftime("%d-%m-%Y")
        end_str = last_dt.strftime("%d-%m-%Y")

        if lang == "hi":
            if diff > 10:
                direction = f"₹{int(diff):,} की बढ़त (तेजी) देखी गई है"
            elif diff < -10:
                direction = f"₹{int(abs(diff)):,} की गिरावट दर्ज की गई है"
            else:
                direction = "भाव लगभग स्थिर रहे हैं"

            answer = (
                f"{crop.name} के भाव में {start_str} से {end_str} के बीच {direction}। "
                f"भाव ₹{int(first_p):,} से बदलकर ₹{int(last_p):,} प्रति क्विंटल पर पहुंचे हैं।"
            )
            follow_up = f"क्या आप {crop.name} का 7-दिवसीय एमएल मूल्य पूर्वानुमान देखना चाहते हैं?"
        else:
            if diff > 10:
                direction = f"increased by ₹{int(diff):,}"
            elif diff < -10:
                direction = f"decreased by ₹{int(abs(diff)):,}"
            else:
                direction = "remained largely stable"

            answer = (
                f"Between {start_str} and {end_str}, modal prices for {crop.name} have {direction}, "
                f"moving from ₹{int(first_p):,} to ₹{int(last_p):,} per quintal."
            )
            follow_up = f"Would you like to inspect the 7-day ML price forecast for {crop.name}?"

        return AssistantQueryResponse(
            intent="PRICE_TREND",
            answer=answer,
            response_language=lang,
            crop_name=crop.name,
            market_name=market.name if market else None,
            data={
                "start_price": first_p,
                "end_price": last_p,
                "change": diff,
                "start_date": start_str,
                "end_date": end_str,
            },
            follow_up_prompt=follow_up,
            clarification_needed=False,
        )

    def _handle_forecast(
        self,
        lang: str,
        crop: Optional[Crop],
        market: Optional[Market],
        horizon: int,
        user_location: Optional[Dict[str, Any]] = None,
        is_near_me: bool = False,
    ) -> AssistantQueryResponse:
        if not crop:
            ans = (
                "कृपया फसल का नाम बताएं जिसका आप मूल्य पूर्वानुमान जानना चाहते हैं।"
                if lang == "hi"
                else "Please specify which crop you would like to view price forecasts for."
            )
            return AssistantQueryResponse(intent="PRICE_FORECAST", answer=ans, response_language=lang, clarification_needed=True)

        if not market and is_near_me and user_location:
            market = self._find_nearest_market(crop.id, user_location)

        if not market:
            subq = (
                self.db.query(PriceRecord.market_id)
                .filter(PriceRecord.crop_id == crop.id)
                .first()
            )
            if subq:
                market = self.db.query(Market).filter(Market.id == subq[0]).first()

        if not market:
            ans = (
                f"{crop.name} के लिए कोई मंडी रिकॉर्ड उपलब्ध नहीं है।"
                if lang == "hi"
                else f"No mandi price history found for {crop.name}."
            )
            return AssistantQueryResponse(intent="PRICE_FORECAST", answer=ans, response_language=lang, crop_name=crop.name)

        is_supp, _, _ = self.forecast_service.is_series_supported(crop, market)
        if not is_supp:
            ans = (
                f"{market.name} मंडी में {crop.name} के लिए अभी मशीन लर्निंग मॉडल सेव नहीं है। "
                f"आप 'मूल्य पूर्वानुमान' पेज पर जाकर इस सीरीज के लिए मॉडल ट्रेन कर सकते हैं।"
                if lang == "hi"
                else f"No trained ML forecasting model is currently saved for {crop.name} at {market.name}. "
                     f"You can trigger training from the Price Forecasts page."
            )
            return AssistantQueryResponse(intent="PRICE_FORECAST", answer=ans, response_language=lang, crop_name=crop.name, market_name=market.name)

        try:
            fc_batch = self.forecast_service.generate_forecast(crop.id, market.id, horizon_days=horizon)
            if not fc_batch.forecasts:
                raise ValueError("No forecast points generated")
            target_pt = fc_batch.forecasts[-1]
            pred_p = int(target_pt.predicted_modal_price)
            tgt_dt = target_pt.forecast_date.strftime("%d-%m-%Y")
            lower_b = int(target_pt.confidence_lower)
            upper_b = int(target_pt.confidence_upper)

            if lang == "hi":
                answer = (
                    f"मशीन लर्निंग मॉडल के अनुसार, {target_pt.market_name} मंडी में {crop.name} का "
                    f"{tgt_dt} तक अनुमानित भाव ₹{pred_p:,} प्रति क्विंटल रहने की संभावना है "
                    f"(95% विश्वास दायरा: ₹{lower_b:,} से ₹{upper_b:,})। "
                    f"यह पूर्वानुमान ऐतिहासिक रुझानों पर आधारित है और बाजार आवक के अनुसार बदल सकता है।"
                )
                follow_up = f"क्या आप {crop.name} के लिए आगामी 14-दिनों का आउटलुक देखना चाहते हैं?"
            else:
                answer = (
                    f"According to the ML model, the projected modal price of {crop.name} at {target_pt.market_name} "
                    f"by {tgt_dt} is ₹{pred_p:,} per quintal (95% confidence interval: ₹{lower_b:,} – ₹{upper_b:,}). "
                    f"Please note this is an algorithmic projection based on past Agmarknet arrivals."
                )
                follow_up = f"Would you like to review the 14-day outlook for {crop.name}?"

            return AssistantQueryResponse(
                intent="PRICE_FORECAST",
                answer=answer,
                response_language=lang,
                crop_name=crop.name,
                market_name=market.name,
                data={
                    "predicted_price": pred_p,
                    "target_date": tgt_dt,
                    "confidence_lower": lower_b,
                    "confidence_upper": upper_b,
                    "horizon_days": horizon,
                },
                follow_up_prompt=follow_up,
                clarification_needed=False,
            )
        except Exception as e:
            logger.error("Forecast generation error: %s", e)
            ans = (
                f"{crop.name} के लिए मॉडल में पर्याप्त हालिया रिकॉर्ड उपलब्ध नहीं होने से पूर्वानुमान नहीं निकाला जा सका।"
                if lang == "hi"
                else f"Insufficient recent observations available to construct forecast for {crop.name}."
            )
            return AssistantQueryResponse(intent="PRICE_FORECAST", answer=ans, response_language=lang, crop_name=crop.name, market_name=market.name)

    def _handle_anomaly_risk(self, lang: str, crop: Optional[Crop], market: Optional[Market]) -> AssistantQueryResponse:
        if not crop:
            ans = (
                "कृपया फसल का नाम बताएं जिसका आप मूल्य जोखिम या विसंगति चेक करना चाहते हैं।"
                if lang == "hi"
                else "Please name the crop you would like to inspect for price anomalies or market risk."
            )
            return AssistantQueryResponse(intent="ANOMALY_RISK", answer=ans, response_language=lang, clarification_needed=True)

        if not market:
            subq = self.db.query(PriceRecord.market_id).filter(PriceRecord.crop_id == crop.id).first()
            if subq:
                market = self.db.query(Market).filter(Market.id == subq[0]).first()

        if not market:
            ans = f"{crop.name} के लिए कोई मंडी रिकॉर्ड उपलब्ध नहीं है।" if lang == "hi" else f"No records found for {crop.name}."
            return AssistantQueryResponse(intent="ANOMALY_RISK", answer=ans, response_language=lang, crop_name=crop.name)

        try:
            anom_res = self.anomaly_service.detect_anomalies(crop.id, market.id)
            risk_res = self.risk_service.calculate_market_risk(crop.id, market.id)

            if anom_res.anomalies_detected_count > 0:
                top_anom = anom_res.anomalies[0]
                dt_str = top_anom.observation_date.strftime("%d-%m-%Y")
                if lang == "hi":
                    answer = (
                        f"{market.name} मंडी में {crop.name} के लिए {dt_str} को एक {top_anom.alert_type} "
                        f"(भाव: ₹{int(top_anom.modal_price):,}) दर्ज हुआ था, जो सामान्य सांख्यिकीय सीमा से अलग था। "
                        f"30-दिवसीय अस्थिरता स्तर: {risk_res.volatility_label}।"
                    )
                else:
                    answer = (
                        f"At {market.name}, a {top_anom.alert_type} of ₹{int(top_anom.modal_price):,} was detected "
                        f"for {crop.name} on {dt_str} (Z-score: {top_anom.modified_z_score:.1f}). "
                        f"30-day volatility level is currently {risk_res.volatility_label}."
                    )
            else:
                if lang == "hi":
                    answer = (
                        f"{market.name} मंडी में {crop.name} के भाव सामान्य सांख्यिकीय सीमा में रहे हैं। "
                        f"हाल के 21 दिनों में कोई असामान्य तेजी या मंदी नहीं देखी गई। 30-दिवसीय अस्थिरता स्तर: {risk_res.volatility_label}।"
                    )
                else:
                    answer = (
                        f"Prices for {crop.name} at {market.name} conform to normal statistical behavior. "
                        f"No price spikes or abnormal drops were detected in the rolling 21-day window. "
                        f"Market volatility index: {risk_res.volatility_label}."
                    )

            return AssistantQueryResponse(
                intent="ANOMALY_RISK",
                answer=answer,
                response_language=lang,
                crop_name=crop.name,
                market_name=market.name,
                data={
                    "anomalies_count": anom_res.anomalies_detected_count,
                    "risk_level": risk_res.risk_level,
                    "volatility_label": risk_res.volatility_label,
                },
                clarification_needed=False,
            )
        except Exception as e:
            logger.error("Anomaly / risk evaluation error: %s", e)
            ans = f"{crop.name} के लिए जोखिम डेटा निकालने में असमर्थ।" if lang == "hi" else f"Unable to fetch risk metrics for {crop.name}."
            return AssistantQueryResponse(intent="ANOMALY_RISK", answer=ans, response_language=lang)

    def _handle_unsupported(self, lang: str, text: str) -> AssistantQueryResponse:
        if lang == "hi":
            answer = (
                "मैं किसान दृष्टि कृषि मंडी सहायक हूँ। मैं आपको विभिन्न मंडियों में फसलों के ताजा भाव, "
                "शुद्ध कमाई की तुलना, मूल्य रुझान, और 7-दिवसीय मूल्य पूर्वानुमान बता सकता हूँ। "
                "कृपया फसल का नाम (उदा. गेहूँ, प्याज, टमाटर) बोलकर भाव पूछें।"
            )
            follow_up = "उदा. पूछें: 'गेहूँ का ताजा भाव क्या है?' या '20 क्विंटल प्याज कहाँ बेचना बेहतर रहेगा?'"
        else:
            answer = (
                "I am the KisanDrishti Agri Assistant. I specialize in APMC mandi crop prices, "
                "inter-mandi net realization after freight, price trends, and 7-day ML forecasts. "
                "Please ask about a specific crop (e.g. Wheat, Onion, Tomato)."
            )
            follow_up = "E.g. ask: 'What is the latest price of Wheat?' or 'Which mandi offers the best return for Onion?'"

        return AssistantQueryResponse(
            intent="UNSUPPORTED",
            answer=answer,
            response_language=lang,
            follow_up_prompt=follow_up,
            clarification_needed=False,
        )
