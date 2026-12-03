import re
import uuid
import logging
from datetime import date, datetime, timezone, timedelta
from typing import Dict, Any, Optional, Tuple, List
from sqlalchemy.orm import Session
from sqlalchemy import desc, or_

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


# Commodity alias dictionary mapping synonyms, transliterations, and Hindi terms to canonical crop search keys
CROP_ALIASES: Dict[str, List[str]] = {
    "Wheat": ["wheat", "gehu", "gehun", "gahu", "गेहूं", "गेहूँ", "गहू"],
    "Rice": ["rice", "paddy", "chawal", "dhan", "basmati", "चावल", "धान", "बासमती"],
    "Tomato": ["tomato", "tomatoes", "tamatar", "टमाटर"],
    "Potato": ["potato", "potatoes", "aloo", "alu", "batata", "आलू", "बटाटा"],
    "Onion": ["onion", "onions", "pyaz", "pyaaj", "kanda", "प्याज", "प्याज़", "कांदा"],
    "Mustard": ["mustard", "sarson", "rai", "sarso", "सरसों", "राई"],
    "Soybean": ["soybean", "soya", "soyabean", "sojabean", "सोयाबीन", "सोया"],
    "Maize": ["maize", "corn", "makka", "bhutta", "मक्का", "भुट्टा"],
    "Gram": ["gram", "chana", "chickpea", "kabuli", "चना", "छोले"],
    "Arhar": ["arhar", "tur", "toor", "pigeon pea", "अरहर", "तुअर", "तूर"],
    "Moong": ["moong", "mung", "green gram", "मूंग", "मूँग", "मुंग"],
    "Urad": ["urad", "black gram", "उड़द", "उदद", "उरद"],
    "Groundnut": ["groundnut", "peanut", "peanuts", "moongfali", "mungfali", "मूंगफली", "मूँगफली"],
    "Apple": ["apple", "apples", "seb", "सेब"],
    "Banana": ["banana", "bananas", "kela", "kele", "केला", "केले"],
    "Mango": ["mango", "mangoes", "aam", "आम", "दशहरी", "लंगड़ा"],
}

# Mandi alias dictionary mapping all dataset mandis (English & Hindi Devanagari)
MARKET_ALIASES: Dict[str, List[str]] = {
    "Azadpur": ["azadpur", "आजादपुर", "आज़ादपुर", "delhi", "दिल्ली"],
    "Karnal": ["karnal", "करनाल"],
    "Khanna": ["khanna", "खन्ना"],
    "Kota": ["kota", "कोटा"],
    "Jaipur": ["jaipur", "जयपुर"],
    "Bharatpur": ["bharatpur", "भरतपुर"],
    "Alwar": ["alwar", "अलवर"],
    "Agra": ["agra", "आगरा"],
    "Amritsar": ["amritsar", "अमृतसर"],
    "Kurukshetra": ["kurukshetra", "कुरुक्षेत्र"],
    "Lasalgaon": ["lasalgaon", "लासलगांव", "लासलगाव"],
    "Nashik": ["nashik", "nasik", "नासिक", "नाशिक"],
    "Farrukhabad": ["farrukhabad", "फर्रुखाबाद", "फ़र्रुख़ाबाद", "फरूखाबाद"],
    "Indore": ["indore", "इंदौर", "इन्दौर"],
    "Bikaner": ["bikaner", "बीकानेर"],
    "Akola": ["akola", "अकोला"],
    "Kanpur": ["kanpur", "कानपुर"],
    "Ujjain": ["ujjain", "उज्जैन"],
    "Rajkot": ["rajkot", "राजकोट"],
    "Surat": ["surat", "सूरत"],
    "Pune": ["pune", "poona", "पुणे", "पूना"],
    "Shimla": ["shimla", "simla", "शिमला"],
    "Varanasi": ["varanasi", "banaras", "kashi", "वाराणसी", "बनारस"],
    "Vashi": ["vashi", "वाशी", "mumbai", "मुंबई", "नवी मुंबई", "navi mumbai"],
}

# Common agricultural commodities that may be queried even when absent from the active DB
KNOWN_EXTERNAL_CROPS: Dict[str, str] = {
    "cotton": "Cotton", "kapas": "Cotton", "कपास": "कपास (Cotton)",
    "sugarcane": "Sugarcane", "ganna": "Sugarcane", "गन्ना": "गन्ना (Sugarcane)",
    "bajra": "Bajra", "बाजरा": "बाजरा (Bajra)",
    "jowar": "Jowar", "ज्वार": "ज्वार (Jowar)",
    "barley": "Barley", "jau": "Barley", "जौ": "जौ (Barley)",
    "masoor": "Masoor", "lentil": "Lentil", "मसूर": "मसूर (Masoor)",
    "garlic": "Garlic", "lahsun": "Garlic", "लहसुन": "लहसुन (Garlic)",
    "ginger": "Ginger", "adrak": "Ginger", "अदरक": "अदरक (Ginger)",
    "turmeric": "Turmeric", "haldi": "Turmeric", "हल्दी": "हल्दी (Turmeric)",
    "chilli": "Chilli", "mirch": "Chilli", "मिर्च": "मिर्च (Chilli)",
    "peas": "Peas", "matar": "Peas", "मटर": "मटर (Peas)",
    "brinjal": "Brinjal", "baingan": "Brinjal", "बैंगन": "बैंगन (Brinjal)",
    "cauliflower": "Cauliflower", "gobhi": "Cauliflower", "गोभी": "गोभी (Cauliflower)",
    "cabbage": "Cabbage", "पत्तागोभी": "पत्तागोभी (Cabbage)",
    "okra": "Okra", "bhindi": "Okra", "भिंडी": "भिंडी (Okra)",
    "saffron": "Saffron", "kesar": "Saffron", "केसर": "केसर (Saffron)",
    "grapes": "Grapes", "angoor": "Grapes", "अंगूर": "अंगूर (Grapes)",
    "orange": "Orange", "santra": "Orange", "संतरा": "संतरा (Orange)",
    "pomegranate": "Pomegranate", "anar": "Pomegranate", "अनार": "अनार (Pomegranate)",
    "papaya": "Papaya", "papita": "Papaya", "पपीता": "पपीता (Papaya)",
    "sesame": "Sesame", "til": "Sesame", "तिल": "तिल (Sesame)",
    "jute": "Jute", "जूट": "जूट (Jute)",
    "coffee": "Coffee", "tea": "Tea", "चाय": "चाय (Tea)",
    "cardamom": "Cardamom", "elaichi": "Cardamom", "इलायची": "इलायची (Cardamom)",
    "quinoa": "Quinoa", "dragonfruit": "Dragonfruit",
}

# Known varieties to verify strictly against PriceRecord.variety
KNOWN_VARIETY_CANDIDATES: Dict[str, str] = {
    "alphonso": "Alphonso", "अल्फांसो": "अल्फांसो (Alphonso)",
    "himsagar": "Himsagar", "हिमसागर": "हिमसागर (Himsagar)",
    "totapuri": "Totapuri", "तोतापुरी": "तोतापुरी (Totapuri)",
    "chaunsa": "Chaunsa", "चौसा": "चौसा (Chaunsa)",
    "durum": "Durum", "ड्यूरम": "ड्यूरम (Durum)",
    "khapli": "Khapli", "खपली": "खपली (Khapli)",
    "sonalika": "Sonalika", "सोनालिका": "सोनालिका (Sonalika)",
    "fuji": "Fuji", "फुजी": "फुजी (Fuji)",
    "kashmiri": "Kashmiri", "कश्मीरी": "कश्मीरी (Kashmiri)",
    "cavendish": "Cavendish", "केवेंडिश": "केवेंडिश (Cavendish)",
    "yellaki": "Yellaki", "येल्लाकी": "येल्लाकी (Yellaki)",
    "sharbati": "Sharbati", "शरबती": "Sharbati",
    "lokwan": "Lokwan", "लोकवान": "Lokwan",
    "dara": "Dara", "दरा": "Dara",
    "basmati": "Basmati", "बासमती": "Basmati",
    "sona masoori": "Sona Masoori",
    "kufri jyoti": "Kufri Jyoti",
    "chipsona": "Chipsona", "चिप्सोना": "Chipsona",
    "kabuli": "Kabuli", "काबुली": "Kabuli",
    "desi": "Desi", "देसी": "Desi",
    "dasheri": "Dasheri", "दशहरी": "Dasheri",
    "langra": "Langra", "लंगड़ा": "Langra",
    "safeda": "Safeda", "सफेदा": "Safeda",
    "pusa bold": "Pusa Bold",
    "royal delicious": "Royal Delicious",
}

KNOWN_NON_DB_CITIES: Dict[str, str] = {
    "patna": "Patna", "पटना": "पटना (Patna)",
    "bhopal": "Bhopal", "भोपाल": "भोपाल (Bhopal)",
    "lucknow": "Lucknow", "लखनऊ": "लखनऊ (Lucknow)",
    "kolkata": "Kolkata", "कोलकाता": "कोलकाता (Kolkata)",
    "chennai": "Chennai", "चेन्नई": "चेन्नई (Chennai)",
    "hyderabad": "Hyderabad", "हैदराबाद": "हैदराबाद (Hyderabad)",
    "bengaluru": "Bengaluru", "bangalore": "Bangalore", "बेंगलुरु": "बेंगलुरु (Bengaluru)",
    "nagpur": "Nagpur", "नागपुर": "नागपुर (Nagpur)",
    "ahmedabad": "Ahmedabad", "अहमदाबाद": "अहमदाबाद (Ahmedabad)",
    "gwalior": "Gwalior", "ग्वालियर": "ग्वालियर (Gwalior)",
    "chandigarh": "Chandigarh", "चंडीगढ़": "चंडीगढ़ (Chandigarh)",
    "raipur": "Raipur", "रायपुर": "रायपुर (Raipur)",
    "ranchi": "Ranchi", "रांची": "रांची (Ranchi)",
    "ludhiana": "Ludhiana", "लुधियाना": "लुधियाना (Ludhiana)",
    "london": "London", "लंदन": "लंदन (London)",
    "paris": "Paris",
}

NON_AGRI_TOPICS = [
    "weather", "cricket", "football", "match", "score", "petrol", "diesel",
    "gold", "silver", "bitcoin", "crypto", "stock market", "sensex", "nifty",
    "prime minister", "president", "movie", "song", "joke", "news", "election",
    "मौसम", "बारिश", "क्रिकेट", "मैच", "पेट्रोल", "डीजल", "सोना", "सोने", "चांदी",
    "प्रधानमंत्री", "समाचार", "चुटकुला", "फिल्म",
]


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

    def _alias_in_text(self, alias: str, lower_text: str) -> bool:
        pattern = r"(?:^|\s|[^\w])" + re.escape(alias.lower()) + r"(?:$|\s|[^\w])"
        return bool(re.search(pattern, lower_text, re.IGNORECASE))

    def _has_crop_in_text(self, text: str) -> bool:
        lower = text.lower()
        for canonical, aliases in CROP_ALIASES.items():
            for alias in aliases:
                if self._alias_in_text(alias, lower):
                    crop = self.db.query(Crop).filter(Crop.name.ilike(f"%{canonical}%")).first()
                    if crop:
                        return True
        db_crops = self.db.query(Crop.name, Crop.hindi_name).all()
        for c_name, h_name in db_crops:
            parts = [p.strip() for p in re.split(r"[/()]", f"{c_name} {h_name or ''}") if len(p.strip()) >= 2]
            for part in parts:
                if self._alias_in_text(part, lower):
                    return True
        return False

    def _has_market_in_text(self, text: str) -> bool:
        lower = text.lower()
        for canonical, aliases in MARKET_ALIASES.items():
            for alias in aliases:
                if self._alias_in_text(alias, lower):
                    search_terms = [canonical] + (["Nasik"] if canonical == "Nashik" else [])
                    conds = [Market.name.ilike(f"%{t}%") for t in search_terms]
                    market = self.db.query(Market).filter(or_(*conds)).first()
                    if market:
                        return True
        db_markets = self.db.query(Market.name, Market.district, Market.state).all()
        for m_name, dist, st in db_markets:
            if "testmarket" in m_name.lower():
                continue
            if self._alias_in_text(m_name, lower) or self._alias_in_text(dist, lower) or (len(st) > 4 and self._alias_in_text(st, lower)):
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

    def _detect_non_agri_topic(self, lower_text: str) -> bool:
        return any(self._alias_in_text(tok, lower_text) for tok in NON_AGRI_TOPICS)

    def _detect_unavailable_crop(self, text: str) -> Optional[str]:
        lower = text.lower()
        for alias, label in KNOWN_EXTERNAL_CROPS.items():
            if self._alias_in_text(alias, lower):
                existing = self.db.query(Crop).filter(Crop.name.ilike(f"%{alias}%")).first()
                if not existing:
                    return label

        # Generic pattern fallback e.g. "price of Saffron" or "केसर का भाव"
        generic_skip = {
            "crop", "crops", "commodity", "selected crop", "my crop", "my selected crop",
            "this", "that", "it", "mandi", "market", "today", "available", "latest", "best",
            "फसल", "मेरी फसल", "इस फसल", "आज", "मंडी", "ताजा", "ताज़ा",
        }
        m_en = re.search(
            r"(?:price|prices|rate|rates|forecast|trend)\s+(?:of|for)\s+([a-zA-Z]{3,25})(?:\s+(?:today|in|at|mandi)|\?|$)",
            lower,
        )
        if m_en:
            cand = m_en.group(1).strip()
            if cand not in generic_skip and not self._has_market_in_text(cand):
                existing = self.db.query(Crop).filter(Crop.name.ilike(f"%{cand}%")).first()
                if not existing and not self._detect_non_agri_topic(cand):
                    return cand.capitalize()

        m_hi = re.search(r"([\u0900-\u097F]{2,20})\s+(?:का|के|की)\s+(?:भाव|दाम|दर|रेट|पूर्वानुमान|रुझान)", text)
        if m_hi:
            cand = m_hi.group(1).strip()
            if cand not in generic_skip and not self._has_market_in_text(cand) and not self._detect_non_agri_topic(cand):
                return cand
        return None

    def _resolve_variety(self, text: str, crop: Crop) -> Tuple[Optional[str], Optional[str], List[str]]:
        """
        Inspects query for a specific crop variety.
        Returns (matched_db_variety, unavailable_variety_label, available_varieties).
        """
        lower = text.lower()
        db_varieties = [
            r[0]
            for r in self.db.query(PriceRecord.variety)
            .filter(PriceRecord.crop_id == crop.id, PriceRecord.variety.isnot(None))
            .distinct()
            .all()
            if r[0]
        ]

        # Check explicit known variety candidates
        for token, label in KNOWN_VARIETY_CANDIDATES.items():
            if self._alias_in_text(token, lower):
                matched = next((v for v in db_varieties if token.lower() in v.lower()), None)
                if matched:
                    return matched, None, db_varieties
                # Avoid false conflict when token equals crop/market name itself (e.g. "Shimla" market)
                if not self._alias_in_text(token, crop.name.lower()):
                    return None, label, db_varieties

        # Check explicit "<X> variety" or "<X> किस्म" syntax
        m_var_en = re.search(r"\b([a-zA-Z]{3,20})\s+variety\b", lower)
        if m_var_en:
            cand = m_var_en.group(1).strip()
            matched = next((v for v in db_varieties if cand in v.lower()), None)
            if matched:
                return matched, None, db_varieties
            return None, cand.capitalize(), db_varieties

        m_var_hi = re.search(r"([\u0900-\u097F]{2,20})\s+किस्म", text)
        if m_var_hi:
            cand = m_var_hi.group(1).strip()
            matched = next((v for v in db_varieties if cand in v.lower()), None)
            if matched:
                return matched, None, db_varieties
            return None, cand, db_varieties

        return None, None, db_varieties

    def _detect_unknown_market(self, text: str) -> Optional[str]:
        lower = text.lower()
        for alias, label in KNOWN_NON_DB_CITIES.items():
            if self._alias_in_text(alias, lower):
                existing = self.db.query(Market).filter(
                    or_(Market.name.ilike(f"%{alias}%"), Market.district.ilike(f"%{alias}%"))
                ).first()
                if not existing:
                    return label

        skip_words = {
            "india", "hindi", "english", "quintal", "mandi", "market", "last", "next",
            "days", "week", "months", "today", "all", "my", "the", "this", "any",
            "which", "what", "best", "good", "better", "local", "nearby", "nearest",
            "specific", "another", "other", "some", "right", "closest", "each", "every",
            "मंडी", "बाजार", "भारत", "हिंदी", "अंग्रेजी", "पिछले", "अगले",
            "सी", "किस", "कौन", "अच्छी", "बेहतर", "सही", "नजदीकी", "नज़दीकी",
            "पास", "अपनी", "किसी", "अन्य", "विशेष", "हर", "एक",
        }
        m_hi = re.search(r"([\u0900-\u097F]{2,20})\s+मंडी", text)
        if m_hi:
            cand = m_hi.group(1).strip()
            if cand not in skip_words and not self._has_market_in_text(cand):
                return cand

        m_en = re.search(r"\b([a-zA-Z]{3,20})\s+mandi\b", lower)
        if m_en:
            cand = m_en.group(1).strip()
            if cand not in skip_words and not self._has_market_in_text(cand):
                return cand.capitalize()

        m_prep = re.search(r"\b(?:in|at)\s+([A-Z][a-zA-Z]{2,20})\b", text)
        if m_prep:
            cand = m_prep.group(1).strip()
            if cand.lower() not in skip_words and not self._has_market_in_text(cand) and not self._has_crop_in_text(cand):
                return cand
        return None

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
        lower_query = raw_query.lower()
        lang = self._detect_language(raw_query, req.language_hint)
        user_location = context.get("location")

        # Immediately deflect clearly out-of-scope non-agricultural topics
        if self._detect_non_agri_topic(lower_query) and not self._has_crop_in_text(raw_query):
            resp = self._handle_unsupported(lang, raw_query)
            session_data["updated_at"] = datetime.now(timezone.utc)
            resp.session_id = session_id
            return resp

        has_explicit_crop = self._has_crop_in_text(raw_query)
        has_explicit_market = self._has_market_in_text(raw_query)
        is_near_me = any(w in lower_query for w in [
            "near me", "nearest", "पास की", "पास के", "नजदीक", "नज़दीक", "स्थानीय", "my location", "मेरे पास", "मेरे नजदीक"
        ])
        is_affirmation = any(self._alias_in_text(w, lower_query) for w in [
            "yes", "yeah", "yep", "ok", "okay", "haan", "han", "हाँ", "हां", "जी"
        ])
        is_elliptical = any(lower_query.strip().startswith(prefix) for prefix in ["और ", "and ", "what about", "how about", "aur "])

        # Check for unavailable commodity (only if no known DB crop matched)
        unavailable_crop = None if has_explicit_crop else self._detect_unavailable_crop(raw_query)
        if unavailable_crop:
            ans = (
                f"वर्तमान डेटाबेस में '{unavailable_crop}' के मंडी भाव रिकॉर्ड उपलब्ध नहीं हैं। "
                f"कृपया उपलब्ध फसलों (जैसे गेहूँ, धान, सरसों, चना, अरहर, मूंग, उड़द, सोयाबीन, मूंगफली, आलू, प्याज, टमाटर, सेब, केला, आम) के बारे में पूछें।"
                if lang == "hi"
                else f"Data for '{unavailable_crop}' is not available in the current KisanDrishti dataset. "
                     f"Available commodities include Wheat, Rice/Paddy, Mustard, Gram, Maize, Arhar/Tur, Moong, Urad, Soybean, Groundnut, Onion, Potato, Tomato, Apple, Banana, and Mango."
            )
            resp = AssistantQueryResponse(
                intent="UNAVAILABLE_DATA",
                answer=ans,
                response_language=lang,
                clarification_needed=False,
            )
            session_data["updated_at"] = datetime.now(timezone.utc)
            resp.session_id = session_id
            return resp

        # Check for explicit non-existent market/mandi
        unknown_market = None if (has_explicit_market or is_near_me) else self._detect_unknown_market(raw_query)
        if unknown_market:
            ans = (
                f"माफ कीजिए, '{unknown_market}' मंडी वर्तमान डेटाबेस में उपलब्ध नहीं है। इसलिए इसके लिए सत्यापित मंडी भाव या पूर्वानुमान नहीं दिखाया जा सकता।"
                if lang == "hi"
                else f"Sorry, '{unknown_market}' mandi is not available in the current KisanDrishti dataset, so no price or forecast records can be provided for it."
            )
            resp = AssistantQueryResponse(
                intent="UNAVAILABLE_DATA",
                answer=ans,
                response_language=lang,
                clarification_needed=False,
            )
            session_data["updated_at"] = datetime.now(timezone.utc)
            resp.session_id = session_id
            return resp

        resolved_from_clarification = False
        variety_filter: Optional[str] = None

        # Multi-turn clarification answering logic:
        if context.get("pending_clarification") == "mandi" and (
            has_explicit_market
            or is_near_me
            or (is_affirmation and context.get("pending_nearest_market_id"))
        ) and not has_explicit_crop:
            crop_obj = self.db.query(Crop).filter(Crop.id == context.get("last_crop_id")).first() if context.get("last_crop_id") else None
            if is_affirmation and context.get("pending_nearest_market_id") and not has_explicit_market:
                market_obj = self.db.query(Market).filter(Market.id == context.get("pending_nearest_market_id")).first()
            elif is_near_me:
                market_obj = self._find_nearest_market(crop_obj.id if crop_obj else None, user_location)
            else:
                _, market_obj = self._resolve_market(raw_query, {})
            context.pop("pending_clarification", None)
            context.pop("pending_nearest_market_id", None)
            resolved_from_clarification = True
            intent = context.get("last_intent", "LATEST_PRICE")
            quantity = self._resolve_quantity(raw_query, context)
            horizon = self._resolve_horizon(raw_query)
        elif is_elliptical and has_explicit_crop and not has_explicit_market:
            # Elliptical follow-up: e.g. "What about Potato?" retains previous market if valid for that crop
            _, crop_obj = self._resolve_crop(raw_query, {})
            market_obj = self.db.query(Market).filter(Market.id == context.get("last_market_id")).first() if context.get("last_market_id") else None
            intent = context.get("last_intent", "LATEST_PRICE")
            quantity = self._resolve_quantity(raw_query, context)
            horizon = self._resolve_horizon(raw_query)
        else:
            # Standard resolution (retain context crop/market smoothly for follow-ups)
            crop_context = context if not has_explicit_crop else {}
            market_context = context if (is_elliptical or not has_explicit_crop) else {}
            _, crop_obj = self._resolve_crop(raw_query, crop_context)
            _, market_obj = self._resolve_market(raw_query, market_context)
            quantity = self._resolve_quantity(raw_query, context)
            horizon = self._resolve_horizon(raw_query)
            intent = self._classify_intent(
                raw_query,
                context,
                crop_obj,
                market_obj,
                has_explicit_crop=has_explicit_crop,
                has_explicit_market=has_explicit_market,
            )

        # Variety check (only when a crop was resolved)
        if crop_obj:
            matched_var, unavailable_var, available_vars = self._resolve_variety(raw_query, crop_obj)
            if unavailable_var:
                avail_list = ", ".join(available_vars) if available_vars else ("कोई नहीं" if lang == "hi" else "None")
                ans = (
                    f"{crop_obj.name} की '{unavailable_var}' किस्म के रिकॉर्ड डेटाबेस में उपलब्ध नहीं हैं। उपलब्ध किस्में: {avail_list}।"
                    if lang == "hi"
                    else f"No price records are available for the '{unavailable_var}' variety of {crop_obj.name} in the dataset. Available varieties: {avail_list}."
                )
                resp = AssistantQueryResponse(
                    intent="UNAVAILABLE_DATA",
                    answer=ans,
                    response_language=lang,
                    crop_name=crop_obj.name,
                    clarification_needed=False,
                )
                session_data["updated_at"] = datetime.now(timezone.utc)
                resp.session_id = session_id
                return resp
            variety_filter = matched_var

        # 3. Intent Routing & Real Execution
        effective_market = (
            market_obj
            if (has_explicit_market or is_elliptical or resolved_from_clarification or (not has_explicit_crop and market_obj))
            else None
        )

        if intent == "HIGHEST_PRICE":
            resp = self._handle_highest_price(lang, crop_obj, is_near_me=is_near_me, user_location=user_location)
        elif intent == "BEST_MANDI":
            resp = self._handle_best_mandi(lang, crop_obj, market_obj, quantity, user_location=user_location, is_near_me=is_near_me)
        elif intent == "PRICE_FORECAST":
            resp = self._handle_forecast(
                lang, crop_obj, effective_market, horizon,
                user_location=user_location, is_near_me=is_near_me,
            )
        elif intent == "PRICE_TREND":
            resp = self._handle_price_trend(lang, crop_obj, effective_market)
        elif intent == "ANOMALY_RISK":
            resp = self._handle_anomaly_risk(lang, crop_obj, effective_market)
        elif intent == "LATEST_PRICE":
            resp = self._handle_latest_price(
                lang,
                crop_obj,
                effective_market,
                raw_query=raw_query,
                user_location=user_location,
                is_near_me=is_near_me,
                variety_filter=variety_filter,
            )
        else:
            resp = self._handle_unsupported(lang, raw_query)

        # Update session memory
        if crop_obj:
            context["last_crop_id"] = crop_obj.id
            context["last_crop_name"] = crop_obj.name
        if effective_market and not resp.clarification_needed:
            context["last_market_id"] = effective_market.id
            context["last_market_name"] = effective_market.name
            context.pop("pending_clarification", None)
            context.pop("pending_nearest_market_id", None)
        if quantity:
            context["last_quantity"] = quantity
        if intent not in ("UNSUPPORTED", "UNAVAILABLE_DATA"):
            context["last_intent"] = intent

        if resp.clarification_needed and crop_obj:
            context["pending_clarification"] = "mandi"
            context["last_crop_id"] = crop_obj.id
            context["last_crop_name"] = crop_obj.name
            if resp.data and resp.data.get("nearest_market_id"):
                context["pending_nearest_market_id"] = resp.data["nearest_market_id"]

        session_data["updated_at"] = datetime.now(timezone.utc)
        resp.session_id = session_id
        return resp

    def _detect_language(self, text: str, hint: Optional[str]) -> str:
        if re.search(r"[\u0900-\u097F]", text):
            return "hi"
        if hint in ("hi", "en"):
            return hint
        hindi_keywords = ["bhav", "kya", "mandi", "kahan", "kaun", "zyada", "bechna", "kitna", "daam"]
        lower = text.lower()
        if any(w in lower for w in hindi_keywords):
            return "hi"
        return "en"

    def _resolve_crop(self, text: str, context: Dict[str, Any]) -> Tuple[Optional[str], Optional[Crop]]:
        lower = text.lower()
        for canonical, aliases in CROP_ALIASES.items():
            for alias in aliases:
                if self._alias_in_text(alias, lower):
                    crop = self.db.query(Crop).filter(Crop.name.ilike(f"%{canonical}%")).first()
                    if crop:
                        return canonical, crop

        db_crops = self.db.query(Crop).all()
        for c in db_crops:
            parts = [p.strip() for p in re.split(r"[/()]", f"{c.name} {c.hindi_name or ''}") if len(p.strip()) >= 2]
            if any(self._alias_in_text(part, lower) for part in parts):
                return c.name, c

        if "last_crop_id" in context:
            c = self.db.query(Crop).filter(Crop.id == context["last_crop_id"]).first()
            if c:
                return c.name, c

        return None, None

    def _resolve_market(self, text: str, context: Dict[str, Any]) -> Tuple[Optional[str], Optional[Market]]:
        lower = text.lower()
        for canonical, aliases in MARKET_ALIASES.items():
            for alias in aliases:
                if self._alias_in_text(alias, lower):
                    search_terms = [canonical] + (["Nasik"] if canonical == "Nashik" else [])
                    conds = [Market.name.ilike(f"%{t}%") for t in search_terms]
                    market = self.db.query(Market).filter(or_(*conds)).first()
                    if market:
                        return canonical, market

        db_markets = self.db.query(Market).all()
        for m in db_markets:
            if "testmarket" in m.name.lower():
                continue
            if self._alias_in_text(m.name, lower) or self._alias_in_text(m.district, lower):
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
        has_explicit_crop: bool = False,
        has_explicit_market: bool = False,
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

        # Latest price intent requires explicit price-related vocabulary
        if any(w in lower for w in [
            "price", "prices", "rate", "rates", "bhav", "daam", "kitna",
            "भाव", "दाम", "दर", "ताजा भाव", "ताज़ा भाव", "today's price", "todays price",
            "का भाव", "के भाव", "भाव क्या", "उपलब्ध भाव", "नया उपलब्ध भाव", "available price", "latest available"
        ]) or (has_explicit_crop and any(w in lower for w in ["what is", "क्या है", "कितना है", "बताओ", "tell me"])):
            return "LATEST_PRICE"

        # Follow-up intent inheritance (elliptical or short crop/mandi switches when prior intent exists)
        if context.get("last_intent"):
            if (
                any(lower.startswith(prefix) for prefix in ["और ", "and ", "what about", "how about", "aur "])
                or (has_explicit_market and not has_explicit_crop)
                or (has_explicit_crop and len(lower.split()) <= 5)
            ):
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
        is_historical_old = (date.today() - pr.observation_date).days > 7

        if lang == "hi":
            hist_note = " (ऐतिहासिक रिकॉर्ड — आज का लाइव भाव उपलब्ध नहीं)" if is_historical_old else ""
            answer = (
                f"डेटाबेस में दर्ज रिकॉर्ड के अनुसार, सबसे अधिक भाव {c_name} का "
                f"{m_name} मंडी ({m_state}) में ₹{int(pr.modal_price):,} प्रति क्विंटल दर्ज हुआ था। "
                f"यह जानकारी {dt_str} के नीलामी सौदे पर आधारित है{hist_note}।"
            )
            follow_up = f"क्या आप {c_name} के लिए अन्य नजदीकी मंडियों की तुलना देखना चाहते हैं?"
        else:
            hist_note = " (historical record — live auction data for today is not available)" if is_historical_old else ""
            answer = (
                f"According to verified records, the highest modal price recorded is for {c_name} at "
                f"{m_name} mandi ({m_state}) at ₹{int(pr.modal_price):,} per quintal, observed on {dt_str}{hist_note}."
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
                "iso_date": pr.observation_date.isoformat(),
                "is_historical": True,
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
        variety_filter: Optional[str] = None,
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
        is_asking_available_general = any(w in raw_query.lower() for w in [
            "available", "uplabdh", "उपलब्ध", "overall", "across"
        ])
        if not market and not is_asking_available_general:
            loc_name = user_location.get("city") or user_location.get("region") if user_location else None
            nearest_m = self._find_nearest_market(crop.id, user_location) if user_location else None
            # Build truthful list of actual mandis carrying this crop
            valid_mandi_names = [
                r[0]
                for r in self.db.query(Market.name)
                .join(PriceRecord, PriceRecord.market_id == Market.id)
                .filter(PriceRecord.crop_id == crop.id)
                .distinct()
                .limit(4)
                .all()
            ]
            example_mandis = ", ".join(valid_mandi_names) if valid_mandi_names else "Azadpur, Karnal, Kota"

            if loc_name and nearest_m:
                if lang == "hi":
                    ans = (
                        f"आप {crop.name} का भाव अपनी नजदीकी {nearest_m.name} मंडी ({nearest_m.state}) में देखना चाहते हैं, "
                        f"या किसी अन्य विशिष्ट मंडी (जैसे {example_mandis}) का?"
                    )
                else:
                    ans = (
                        f"Would you like the {crop.name} price in your nearest mandi ({nearest_m.name}, {nearest_m.state}), "
                        f"or a specific mandi (e.g., {example_mandis})?"
                    )
            else:
                if lang == "hi":
                    ans = f"आप किस मंडी (जैसे {example_mandis}) के लिए {crop.name} का भाव जानना चाहते हैं?"
                else:
                    ans = f"Which mandi would you like to check the {crop.name} price for? (e.g., {example_mandis})"

            return AssistantQueryResponse(
                intent="LATEST_PRICE",
                answer=ans,
                response_language=lang,
                crop_name=crop.name,
                data={"nearest_market_id": nearest_m.id} if (loc_name and nearest_m) else {},
                clarification_needed=True,
            )

        query = (
            self.db.query(PriceRecord, Market.name.label("market_name"), Market.state.label("market_state"))
            .join(Market, PriceRecord.market_id == Market.id)
            .filter(PriceRecord.crop_id == crop.id)
        )
        if market:
            query = query.filter(PriceRecord.market_id == market.id)
        if variety_filter:
            query = query.filter(PriceRecord.variety.ilike(f"%{variety_filter}%"))

        record = query.order_by(desc(PriceRecord.observation_date)).first()
        if not record:
            valid_mandis = [
                r[0]
                for r in self.db.query(Market.name)
                .join(PriceRecord, PriceRecord.market_id == Market.id)
                .filter(PriceRecord.crop_id == crop.id)
                .distinct()
                .all()
            ]
            avail_note_hi = f" उपलब्ध मंडियां: {', '.join(valid_mandis)}।" if valid_mandis else ""
            avail_note_en = f" Recorded mandis for {crop.name}: {', '.join(valid_mandis)}." if valid_mandis else ""
            m_txt = f"{market.name} मंडी में " if market else ""
            ans = (
                f"{m_txt}{crop.name} के लिए डेटाबेस में कोई मूल्य रिकॉर्ड उपलब्ध नहीं है।{avail_note_hi}"
                if lang == "hi"
                else f"No price records are available for {crop.name}{f' at {market.name}' if market else ''} in the dataset.{avail_note_en}"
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
        is_historical_old = (date.today() - pr.observation_date).days > 7

        if lang == "hi":
            if is_historical_old:
                answer = (
                    f"{m_name} मंडी ({m_state}) में आज का लाइव भाव उपलब्ध नहीं है; डेटाबेस में {crop.name} का अंतिम ऐतिहासिक मोडल भाव "
                    f"₹{int(pr.modal_price):,} प्रति क्विंटल दर्ज हुआ था (न्यूनतम: ₹{int(pr.min_price):,}, अधिकतम: ₹{int(pr.max_price):,})। "
                    f"यह जानकारी {dt_str} के ऐतिहासिक रिकॉर्ड पर आधारित है।"
                )
            else:
                answer = (
                    f"{m_name} मंडी ({m_state}) में {crop.name} का नवीनतम दर्ज मोडल भाव ₹{int(pr.modal_price):,} प्रति क्विंटल रहा। "
                    f"नीलामी में न्यूनतम भाव ₹{int(pr.min_price):,} और अधिकतम भाव ₹{int(pr.max_price):,} था। "
                    f"यह जानकारी {dt_str} के रिकॉर्ड पर आधारित है।"
                )
            follow_up = f"क्या आप जानना चाहते हैं कि {crop.name} बेचने पर किस मंडी में सबसे अधिक शुद्ध कमाई होगी?"
        else:
            if is_historical_old:
                answer = (
                    f"At {m_name} mandi ({m_state}), live price data for today is not available; the latest historical recorded "
                    f"modal price of {crop.name} is ₹{int(pr.modal_price):,} per quintal (range: ₹{int(pr.min_price):,} – ₹{int(pr.max_price):,}). "
                    f"This historical record was observed on {dt_str}."
                )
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
                "iso_date": pr.observation_date.isoformat(),
                "is_historical": True,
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

        record_count = (
            self.db.query(PriceRecord)
            .filter(PriceRecord.crop_id == crop.id, PriceRecord.market_id == market.id)
            .count()
        )
        if record_count < 40:
            ans = (
                f"{market.name} मंडी में {crop.name} के लिए पूर्वानुमान मॉडल चलाने हेतु पर्याप्त ऐतिहासिक रिकॉर्ड उपलब्ध नहीं हैं "
                f"(उपलब्ध रिकॉर्ड: {record_count}, न्यूनतम आवश्यक: 40)।"
                if lang == "hi"
                else f"Insufficient historical records exist for {crop.name} at {market.name} to run the forecasting model "
                     f"(available: {record_count}, minimum required: 40)."
            )
            return AssistantQueryResponse(intent="PRICE_FORECAST", answer=ans, response_language=lang, crop_name=crop.name, market_name=market.name)

        is_supp, _, _ = self.forecast_service.is_series_supported(crop, market)
        if not is_supp:
            ans = (
                f"{market.name} मंडी में {crop.name} के लिए अभी प्रशिक्षित मशीन लर्निंग मॉडल सेव नहीं है। "
                f"आप 'अनुमानित भाव' पेज पर जाकर इस सीरीज के लिए मॉडल ट्रेन कर सकते हैं।"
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
                    f"मशीन लर्निंग पूर्वानुमान (अनुमान, वास्तविक नीलामी भाव नहीं) के अनुसार, {target_pt.market_name} मंडी में {crop.name} का "
                    f"{tgt_dt} तक अनुमानित भाव ₹{pred_p:,} प्रति क्विंटल रहने की संभावना है "
                    f"(95% विश्वास दायरा: ₹{lower_b:,} से ₹{upper_b:,})। "
                    f"यह ऐतिहासिक रुझानों पर आधारित सांख्यिकीय पूर्वानुमान है।"
                )
                follow_up = f"क्या आप {crop.name} के लिए आगामी 14-दिनों का आउटलुक देखना चाहते हैं?"
            else:
                answer = (
                    f"According to the ML forecast model (an algorithmic projection, not an observed price), the projected modal price of {crop.name} at {target_pt.market_name} "
                    f"by {tgt_dt} is ₹{pred_p:,} per quintal (95% confidence interval: ₹{lower_b:,} – ₹{upper_b:,}). "
                    f"This estimate is derived from historical Agmarknet patterns."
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
                    "iso_date": target_pt.forecast_date.isoformat(),
                    "confidence_lower": lower_b,
                    "confidence_upper": upper_b,
                    "horizon_days": horizon,
                    "is_forecast": True,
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
            risk_res = self.risk_service.evaluate_market_risk(crop.id, market.id)

            if risk_res.status == "insufficient_data" and anom_res.status == "insufficient_baseline":
                ans = (
                    f"{market.name} मंडी में {crop.name} के लिए जोखिम और विसंगति विश्लेषण हेतु पर्याप्त ऐतिहासिक रिकॉर्ड उपलब्ध नहीं हैं ({risk_res.observations_count} रिकॉर्ड मिले)।"
                    if lang == "hi"
                    else f"Insufficient historical records ({risk_res.observations_count} found) to evaluate risk or price anomalies for {crop.name} at {market.name}."
                )
                return AssistantQueryResponse(intent="ANOMALY_RISK", answer=ans, response_language=lang, crop_name=crop.name, market_name=market.name)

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
