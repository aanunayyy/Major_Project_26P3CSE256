import logging
import re
from datetime import datetime, date
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Set

import pandas as pd
from sqlalchemy.orm import Session

from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.schemas.admin import DataImportSummary

logger = logging.getLogger(__name__)

# Standard Indian commodity English <-> Hindi mappings
CROP_METADATA_MAP = {
    # Cereals
    "wheat": {"name": "Wheat (गेहूं)", "hindi_name": "गेहूं", "category": "Cereal", "unit": "Quintal"},
    "mustard": {"name": "Mustard (सरसों)", "hindi_name": "सरसों", "category": "Oilseed", "unit": "Quintal"},
    "paddy(dhan)": {"name": "Paddy / Rice (धान)", "hindi_name": "धान", "category": "Cereal", "unit": "Quintal"},
    "paddy": {"name": "Paddy / Rice (धान)", "hindi_name": "धान", "category": "Cereal", "unit": "Quintal"},
    "rice": {"name": "Paddy / Rice (धान)", "hindi_name": "धान", "category": "Cereal", "unit": "Quintal"},
    "maize": {"name": "Maize (मक्का)", "hindi_name": "मक्का", "category": "Cereal", "unit": "Quintal"},
    # Pulses
    "gram": {"name": "Gram / Chana (चना)", "hindi_name": "चना", "category": "Pulse", "unit": "Quintal"},
    "chana": {"name": "Gram / Chana (चना)", "hindi_name": "चना", "category": "Pulse", "unit": "Quintal"},
    "arhar(tur)": {"name": "Arhar / Tur (अरहर / तुअर)", "hindi_name": "अरहर / तुअर", "category": "Pulse", "unit": "Quintal"},
    "arhar": {"name": "Arhar / Tur (अरहर / तुअर)", "hindi_name": "अरहर / तुअर", "category": "Pulse", "unit": "Quintal"},
    "tur": {"name": "Arhar / Tur (अरहर / तुअर)", "hindi_name": "अरहर / तुअर", "category": "Pulse", "unit": "Quintal"},
    "moong": {"name": "Moong (मूंग)", "hindi_name": "मूंग", "category": "Pulse", "unit": "Quintal"},
    "urad": {"name": "Urad (उड़द)", "hindi_name": "उड़द", "category": "Pulse", "unit": "Quintal"},
    # Oilseeds
    "soyabean": {"name": "Soybean (सोयाबीन)", "hindi_name": "सोयाबीन", "category": "Oilseed", "unit": "Quintal"},
    "soybean": {"name": "Soybean (सोयाबीन)", "hindi_name": "सोयाबीन", "category": "Oilseed", "unit": "Quintal"},
    "groundnut": {"name": "Groundnut (मूंगफली)", "hindi_name": "मूंगफली", "category": "Oilseed", "unit": "Quintal"},
    # Vegetables
    "onion": {"name": "Onion (प्याज)", "hindi_name": "प्याज", "category": "Vegetable", "unit": "Quintal"},
    "potato": {"name": "Potato (आलू)", "hindi_name": "आलू", "category": "Vegetable", "unit": "Quintal"},
    "tomato": {"name": "Tomato (टमाटर)", "hindi_name": "टमाटर", "category": "Vegetable", "unit": "Quintal"},
    # Fruits
    "apple": {"name": "Apple (सेब)", "hindi_name": "सेब", "category": "Fruit", "unit": "Quintal"},
    "banana": {"name": "Banana (केला)", "hindi_name": "केला", "category": "Fruit", "unit": "Quintal"},
    "mango": {"name": "Mango (आम)", "hindi_name": "आम", "category": "Fruit", "unit": "Quintal"},
}

# Known Mandi Coordinates for spatial map lookup
KNOWN_MANDI_COORDINATES = {
    ("azadpur", "nct of delhi"): (28.7166, 77.1722),
    ("azadpur", "delhi"): (28.7166, 77.1722),
    ("karnal", "haryana"): (29.6857, 76.9905),
    ("khanna", "punjab"): (30.7071, 76.2168),
    ("kota", "rajasthan"): (25.1800, 75.8300),
    ("jaipur", "rajasthan"): (26.8322, 75.7610),
    ("bharatpur", "rajasthan"): (27.2170, 77.4900),
    ("alwar", "rajasthan"): (27.5530, 76.6346),
    ("agra", "uttar pradesh"): (27.1767, 78.0081),
    ("amritsar", "punjab"): (31.6340, 74.8723),
    ("kurukshetra", "haryana"): (29.9695, 76.8783),
    ("lasalgaon", "maharashtra"): (20.1478, 74.2257),
    ("nashik", "maharashtra"): (19.9975, 73.7898),
    ("farrukhabad", "uttar pradesh"): (27.3826, 79.5830),
    ("kanpur", "uttar pradesh"): (26.4499, 80.3319),
    ("varanasi", "uttar pradesh"): (25.3176, 82.9739),
    ("indore", "madhya pradesh"): (22.7196, 75.8577),
    ("ujjain", "madhya pradesh"): (23.1765, 75.7885),
    ("bikaner", "rajasthan"): (28.0229, 73.3119),
    ("akola", "maharashtra"): (20.7002, 77.0082),
    ("pune", "maharashtra"): (18.5204, 73.8567),
    ("surat", "gujarat"): (21.1702, 72.8311),
    ("rajkot", "gujarat"): (22.3039, 70.8022),
    ("shimla", "himachal pradesh"): (31.1048, 77.1734),
}


def parse_date_safely(date_val: Any) -> Optional[date]:
    """Parse string or timestamp into datetime.date supporting multiple formats."""
    if date_val is None or pd.isna(date_val):
        return None
    if isinstance(date_val, (date, datetime)):
        return date_val if isinstance(date_val, date) else date_val.date()

    date_str = str(date_val).strip()
    if not date_str:
        return None

    formats = [
        "%d/%m/%Y",
        "%Y-%m-%d",
        "%d-%m-%Y",
        "%Y/%m/%d",
        "%d.%m.%Y",
        "%d-%b-%Y",
        "%d %b %Y",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    return None


def normalize_column_name(col: str) -> str:
    """Strip, lowercase, and remove special characters."""
    return re.sub(r"[^a-z0-9_]", "", col.strip().lower().replace(" ", "_"))


def resolve_column_mappings(df_cols: List[str]) -> Dict[str, str]:
    """
    Intelligently map varying dataset column names to canonical schema keys.
    Supports Agmarknet, OGD India, e-NAM, and generic CSVs.
    """
    col_lookup = {normalize_column_name(c): c for c in df_cols}

    mapping_rules = {
        "state": ["state", "state_name"],
        "district": ["district", "district_name"],
        "market": ["market", "market_name", "mandi", "mandi_name"],
        "commodity": ["commodity", "crop", "commodity_name", "crop_name"],
        "variety": ["variety", "crop_variety"],
        "grade": ["grade", "quality_grade"],
        "date": ["arrival_date", "date", "reported_date", "observation_date", "price_date"],
        "min_price": ["min_price", "min_x0020_price", "minimum_price", "min"],
        "max_price": ["max_price", "max_x0020_price", "maximum_price", "max"],
        "modal_price": ["modal_price", "modal_x0020_price", "modal"],
        "arrival_qty": ["arrival_qty_tonnes", "arrivals_in_tonnes", "arrivals", "arrival_tonnes", "arrival_qty"],
        "price_unit": ["price_unit", "unit", "denomination"],
    }

    resolved = {}
    for target_key, candidate_names in mapping_rules.items():
        for candidate in candidate_names:
            if candidate in col_lookup:
                resolved[target_key] = col_lookup[candidate]
                break

    # Required fields check
    required_keys = ["market", "commodity", "date", "modal_price"]
    missing = [k for k in required_keys if k not in resolved]
    if missing:
        raise ValueError(
            f"Dataset is missing required columns. Could not resolve: {missing}. "
            f"Available dataset columns were: {df_cols}"
        )

    return resolved


class AgriculturalDataIngestionPipeline:
    """
    Robust, idempotent agricultural data ingestion engine.
    Validates, standardizes, deduplicates, and loads records into SQLAlchemy database.
    """

    def __init__(self, db: Session):
        self.db = db
        self._crop_cache: Dict[str, Crop] = {}
        self._market_cache: Dict[Tuple[str, str, str], Market] = {}
        self._load_caches()

    def _load_caches(self):
        """Preload existing crops and markets into memory for fast idempotent lookups."""
        for c in self.db.query(Crop).all():
            self._crop_cache[c.name.lower()] = c

        for m in self.db.query(Market).all():
            key = (m.name.lower(), m.state.lower(), m.district.lower())
            self._market_cache[key] = m

    def get_or_create_crop(self, raw_crop_name: str, unit: str = "Quintal") -> Tuple[Crop, bool]:
        """Resolves or inserts Crop entity with English/Hindi canonical representation."""
        clean_key = raw_crop_name.strip().lower()
        meta = CROP_METADATA_MAP.get(clean_key)

        canonical_name = meta["name"] if meta else raw_crop_name.strip().title()
        lookup_key = canonical_name.lower()

        if lookup_key in self._crop_cache:
            return self._crop_cache[lookup_key], False

        new_crop = Crop(
            name=canonical_name,
            hindi_name=meta["hindi_name"] if meta else None,
            category=meta["category"] if meta else "Field Crop",
            standard_unit=unit,
        )
        self.db.add(new_crop)
        self.db.commit()
        self.db.refresh(new_crop)
        self._crop_cache[lookup_key] = new_crop
        return new_crop, True

    def get_or_create_market(self, market_name: str, state_name: str, district_name: str) -> Tuple[Market, bool]:
        """Resolves or inserts Market entity with GPS coordinates if known."""
        m_name = market_name.strip().title()
        s_name = state_name.strip().title()
        d_name = district_name.strip().title()

        cache_key = (m_name.lower(), s_name.lower(), d_name.lower())
        if cache_key in self._market_cache:
            return self._market_cache[cache_key], False

        # Attempt coordinate lookup
        coord = KNOWN_MANDI_COORDINATES.get((m_name.lower(), s_name.lower()))
        lat, lon = coord if coord else (None, None)

        new_market = Market(
            name=m_name,
            state=s_name,
            district=d_name,
            latitude=lat,
            longitude=lon,
        )
        self.db.add(new_market)
        self.db.commit()
        self.db.refresh(new_market)
        self._market_cache[cache_key] = new_market
        return new_market, True

    def ingest_csv(
        self,
        file_path: str,
        source_name: str = "Agmarknet",
        batch_size: int = 1000,
    ) -> DataImportSummary:
        """
        Executes full validation and database loading from CSV file path.
        Returns comprehensive ingestion statistics.
        """
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"Source file not found at: {file_path}")

        # Read CSV
        df = pd.read_csv(file_path, encoding="utf-8-sig")
        total_rows = len(df)

        col_map = resolve_column_mappings(df.columns.tolist())

        # Load existing price keys from database for strict idempotency
        existing_keys: Set[Tuple[int, int, date, str]] = set(
            self.db.query(
                PriceRecord.crop_id,
                PriceRecord.market_id,
                PriceRecord.observation_date,
                PriceRecord.variety,
            ).all()
        )

        accepted_count = 0
        rejected_count = 0
        skipped_count = 0
        duplicate_count = 0
        crops_created = 0
        markets_created = 0

        rejection_reasons: Dict[str, int] = {
            "missing_or_invalid_date": 0,
            "missing_or_invalid_modal_price": 0,
            "negative_price": 0,
            "min_exceeds_max": 0,
            "missing_market_or_crop": 0,
        }

        records_to_insert: List[PriceRecord] = []
        processed_rows: List[Dict[str, Any]] = []

        for idx, row in df.iterrows():
            raw_crop = str(row[col_map["commodity"]]).strip() if pd.notna(row[col_map["commodity"]]) else ""
            raw_market = str(row[col_map["market"]]).strip() if pd.notna(row[col_map["market"]]) else ""
            raw_state = str(row[col_map.get("state", col_map["market"])]).strip() if "state" in col_map and pd.notna(row[col_map["state"]]) else "India"
            raw_district = str(row[col_map.get("district", col_map["market"])]).strip() if "district" in col_map and pd.notna(row[col_map["district"]]) else raw_market

            if not raw_crop or not raw_market:
                rejected_count += 1
                rejection_reasons["missing_market_or_crop"] += 1
                continue

            # Parse Date
            obs_date = parse_date_safely(row[col_map["date"]])
            if not obs_date:
                rejected_count += 1
                rejection_reasons["missing_or_invalid_date"] += 1
                continue

            # Parse Numeric Prices
            try:
                raw_modal = row[col_map["modal_price"]]
                if pd.isna(raw_modal) or str(raw_modal).strip() == "":
                    rejected_count += 1
                    rejection_reasons["missing_or_invalid_modal_price"] += 1
                    continue
                modal_price = float(raw_modal)
            except (ValueError, TypeError):
                rejected_count += 1
                rejection_reasons["missing_or_invalid_modal_price"] += 1
                continue

            if modal_price <= 0:
                rejected_count += 1
                rejection_reasons["negative_price"] += 1
                continue

            # Min and Max prices
            try:
                min_price = float(row[col_map["min_price"]]) if "min_price" in col_map and pd.notna(row[col_map["min_price"]]) else modal_price
                max_price = float(row[col_map["max_price"]]) if "max_price" in col_map and pd.notna(row[col_map["max_price"]]) else modal_price
            except (ValueError, TypeError):
                min_price = modal_price
                max_price = modal_price

            if min_price <= 0 or max_price <= 0:
                rejected_count += 1
                rejection_reasons["negative_price"] += 1
                continue

            if min_price > max_price:
                # Sanitize swapped values rather than dropping if valid numbers
                min_price, max_price = max_price, min_price

            # Variety & Grade
            variety = str(row[col_map["variety"]]).strip() if "variety" in col_map and pd.notna(row[col_map["variety"]]) else "Standard"
            grade = str(row[col_map["grade"]]).strip() if "grade" in col_map and pd.notna(row[col_map["grade"]]) else "FAQ"

            # Arrival volume
            arrival_qty = None
            if "arrival_qty" in col_map and pd.notna(row[col_map["arrival_qty"]]):
                try:
                    arrival_qty = float(row[col_map["arrival_qty"]])
                except (ValueError, TypeError):
                    arrival_qty = None

            unit = str(row[col_map["price_unit"]]).strip() if "price_unit" in col_map and pd.notna(row[col_map["price_unit"]]) else "INR/Quintal"

            # Resolve Entity Foreign Keys
            crop_obj, is_new_crop = self.get_or_create_crop(raw_crop, unit=unit)
            if is_new_crop:
                crops_created += 1

            market_obj, is_new_market = self.get_or_create_market(raw_market, raw_state, raw_district)
            if is_new_market:
                markets_created += 1

            # Check Duplication (Idempotency)
            unique_tuple = (crop_obj.id, market_obj.id, obs_date, variety)
            if unique_tuple in existing_keys:
                duplicate_count += 1
                continue

            existing_keys.add(unique_tuple)

            record = PriceRecord(
                crop_id=crop_obj.id,
                market_id=market_obj.id,
                observation_date=obs_date,
                min_price=min_price,
                max_price=max_price,
                modal_price=modal_price,
                variety=variety,
                grade=grade,
                arrival_qty_tonnes=arrival_qty,
                price_unit=unit,
                source=source_name,
            )
            records_to_insert.append(record)
            accepted_count += 1

            # Add to processed records
            processed_rows.append({
                "crop_id": crop_obj.id,
                "crop_name": crop_obj.name,
                "market_id": market_obj.id,
                "market_name": market_obj.name,
                "state": market_obj.state,
                "district": market_obj.district,
                "observation_date": obs_date,
                "min_price": min_price,
                "max_price": max_price,
                "modal_price": modal_price,
                "variety": variety,
                "grade": grade,
                "arrival_qty_tonnes": arrival_qty,
                "price_unit": unit,
            })

            # Batch commit to prevent high memory consumption
            if len(records_to_insert) >= batch_size:
                self.db.add_all(records_to_insert)
                self.db.commit()
                records_to_insert = []

        # Flush remaining records
        if records_to_insert:
            self.db.add_all(records_to_insert)
            self.db.commit()

        # Export consolidated cleaned dataset for ML feature pipeline
        all_db_records = (
            self.db.query(PriceRecord, Crop.name.label("crop_name"), Market.name.label("market_name"), Market.state.label("state"), Market.district.label("district"))
            .join(Crop, PriceRecord.crop_id == Crop.id)
            .join(Market, PriceRecord.market_id == Market.id)
            .order_by(PriceRecord.observation_date.asc())
            .all()
        )
        if all_db_records:
            all_rows = []
            for p, c_name, m_name, state, district in all_db_records:
                all_rows.append({
                    "crop_id": p.crop_id,
                    "crop_name": c_name,
                    "market_id": p.market_id,
                    "market_name": m_name,
                    "state": state,
                    "district": district,
                    "observation_date": p.observation_date,
                    "min_price": p.min_price,
                    "max_price": p.max_price,
                    "modal_price": p.modal_price,
                    "variety": p.variety,
                    "grade": p.grade,
                    "arrival_qty_tonnes": p.arrival_qty_tonnes,
                    "price_unit": p.price_unit,
                })
            out_csv = Path("data/processed/clean_mandi_prices_2024.csv")
            out_csv.parent.mkdir(parents=True, exist_ok=True)
            pd.DataFrame(all_rows).to_csv(out_csv, index=False)
            logger.info("Synchronized %d records to %s", len(all_rows), out_csv)

        return DataImportSummary(
            source_file=path.name,
            total_rows=total_rows,
            accepted_count=accepted_count,
            rejected_count=rejected_count,
            skipped_count=skipped_count,
            duplicate_count=duplicate_count,
            crops_created=crops_created,
            markets_created=markets_created,
            rejection_reasons={k: v for k, v in rejection_reasons.items() if v > 0},
            status="success",
            message=f"Successfully ingested {accepted_count} price records. {duplicate_count} duplicates skipped. {rejected_count} invalid records rejected.",
        )
