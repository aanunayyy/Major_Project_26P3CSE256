from datetime import date
from typing import List, Optional
from sqlalchemy import or_
from sqlalchemy.orm import Session
from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.schemas.price import PriceRecordCreate, PriceRecordResponse


def get_prices(
    db: Session,
    crop_id: Optional[int] = None,
    market_id: Optional[int] = None,
    variety: Optional[str] = None,
    state: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    sort_by: Optional[str] = "date",
    order: Optional[str] = "desc",
    limit: int = 500,
) -> List[PriceRecordResponse]:
    query = (
        db.query(
            PriceRecord,
            Crop.name.label("crop_name"),
            Market.name.label("market_name"),
            Market.state.label("market_state"),
            Market.district.label("market_district"),
        )
        .join(Crop, PriceRecord.crop_id == Crop.id)
        .join(Market, PriceRecord.market_id == Market.id)
    )

    if crop_id:
        query = query.filter(PriceRecord.crop_id == crop_id)
    if market_id:
        query = query.filter(PriceRecord.market_id == market_id)
    if variety and variety.strip() and variety.strip().lower() != "all":
        query = query.filter(PriceRecord.variety.ilike(variety.strip()))
    if state and state.strip() and state.strip().lower() != "all":
        query = query.filter(Market.state.ilike(f"%{state.strip()}%"))
    if category and category.strip() and category.strip().lower() != "all":
        query = query.filter(Crop.category.ilike(category.strip()))
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Crop.name.ilike(term),
                Crop.hindi_name.ilike(term),
                Market.name.ilike(term),
                Market.state.ilike(term),
                Market.district.ilike(term),
                PriceRecord.variety.ilike(term),
            )
        )
    if start_date:
        query = query.filter(PriceRecord.observation_date >= start_date)
    if end_date:
        query = query.filter(PriceRecord.observation_date <= end_date)

    # Sorting
    sort_column = PriceRecord.modal_price if sort_by == "price" else PriceRecord.observation_date
    if order and order.lower() == "asc":
        query = query.order_by(sort_column.asc())
    else:
        query = query.order_by(sort_column.desc())

    results = query.limit(limit).all()

    price_responses = []
    for price_record, crop_name, market_name, market_state, market_district in results:
        price_responses.append(
            PriceRecordResponse(
                id=price_record.id,
                crop_id=price_record.crop_id,
                market_id=price_record.market_id,
                observation_date=price_record.observation_date,
                min_price=price_record.min_price,
                max_price=price_record.max_price,
                modal_price=price_record.modal_price,
                variety=price_record.variety,
                grade=price_record.grade,
                arrival_qty_tonnes=price_record.arrival_qty_tonnes,
                price_unit=price_record.price_unit,
                source=price_record.source,
                created_at=price_record.created_at,
                crop_name=crop_name,
                market_name=market_name,
                market_state=market_state,
                market_district=market_district,
            )
        )
    return price_responses


def create_price_record(db: Session, record_in: PriceRecordCreate) -> PriceRecord:
    db_obj = PriceRecord(
        crop_id=record_in.crop_id,
        market_id=record_in.market_id,
        observation_date=record_in.observation_date,
        min_price=record_in.min_price,
        max_price=record_in.max_price,
        modal_price=record_in.modal_price,
        variety=record_in.variety,
        grade=record_in.grade,
        arrival_qty_tonnes=record_in.arrival_qty_tonnes,
        price_unit=record_in.price_unit,
        source=record_in.source,
    )
    db.add(db_obj)
    db.commit()
    db.refresh(db_obj)
    return db_obj
