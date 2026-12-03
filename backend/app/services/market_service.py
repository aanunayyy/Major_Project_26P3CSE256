from typing import List, Optional
from sqlalchemy.orm import Session
from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.schemas.market import MarketCreate


def get_all_markets(
    db: Session,
    state: Optional[str] = None,
    crop_id: Optional[int] = None,
    variety: Optional[str] = None,
    category: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
) -> List[Market]:
    """
    Retrieve agricultural markets, optionally filtered by state, crop availability, variety, and crop category.
    """
    query = db.query(Market)

    has_variety = bool(variety and variety.strip() and variety.strip().lower() != "all")
    has_category = bool(category and category.strip() and category.strip().lower() != "all")

    if crop_id is not None or has_variety or has_category:
        query = query.join(PriceRecord, PriceRecord.market_id == Market.id)
        if crop_id is not None:
            query = query.filter(PriceRecord.crop_id == crop_id)
        if has_variety:
            query = query.filter(PriceRecord.variety.ilike(variety.strip()))
        if has_category:
            query = query.join(Crop, PriceRecord.crop_id == Crop.id).filter(Crop.category.ilike(category.strip()))
        query = query.distinct()

    if isinstance(state, str) and state.strip() and state.strip().lower() != "all":
        query = query.filter(Market.state.ilike(f"%{state.strip()}%"))

    return query.order_by(Market.state.asc(), Market.name.asc()).offset(skip).limit(limit).all()


def get_all_states(
    db: Session,
    crop_id: Optional[int] = None,
    variety: Optional[str] = None,
    category: Optional[str] = None,
) -> List[str]:
    """Retrieve distinct states where markets operate, optionally filtered by crop, variety, and category."""
    query = db.query(Market.state)

    has_variety = bool(variety and variety.strip() and variety.strip().lower() != "all")
    has_category = bool(category and category.strip() and category.strip().lower() != "all")

    if crop_id is not None or has_variety or has_category:
        query = query.join(PriceRecord, PriceRecord.market_id == Market.id)
        if crop_id is not None:
            query = query.filter(PriceRecord.crop_id == crop_id)
        if has_variety:
            query = query.filter(PriceRecord.variety.ilike(variety.strip()))
        if has_category:
            query = query.join(Crop, PriceRecord.crop_id == Crop.id).filter(Crop.category.ilike(category.strip()))

    results = query.distinct().order_by(Market.state.asc()).all()
    return [r[0] for r in results if r[0]]


def get_market_by_id(db: Session, market_id: int) -> Optional[Market]:
    return db.query(Market).filter(Market.id == market_id).first()


def create_market(db: Session, market_in: MarketCreate) -> Market:
    db_obj = Market(
        name=market_in.name.strip(),
        state=market_in.state.strip(),
        district=market_in.district.strip(),
        latitude=market_in.latitude,
        longitude=market_in.longitude,
    )
    db.add(db_obj)
    db.commit()
    db.refresh(db_obj)
    return db_obj
