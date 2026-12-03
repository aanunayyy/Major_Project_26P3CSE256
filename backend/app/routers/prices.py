from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database.session import get_db
from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.schemas.price import (
    PriceRecordCreate,
    PriceRecordResponse,
    PriceTrendPoint,
    PriceTrendsResponse,
)
from app.services import price_service

router = APIRouter(prefix="/prices", tags=["Prices"])


@router.get("", response_model=List[PriceRecordResponse])
def list_prices(
    crop_id: Optional[int] = Query(None, description="Filter by crop ID"),
    market_id: Optional[int] = Query(None, description="Filter by market ID"),
    variety: Optional[str] = Query(None, description="Filter by crop variety"),
    state: Optional[str] = Query(None, description="Filter by state name"),
    category: Optional[str] = Query(None, description="Filter by crop category"),
    search: Optional[str] = Query(None, description="Search commodity, mandi, state, district, or variety"),
    start_date: Optional[date] = Query(None, description="Filter prices on or after YYYY-MM-DD"),
    end_date: Optional[date] = Query(None, description="Filter prices on or before YYYY-MM-DD"),
    sort_by: Optional[str] = Query("date", pattern="^(date|price)$", description="Sort by 'date' or 'price'"),
    order: Optional[str] = Query("desc", pattern="^(asc|desc)$", description="Sort order 'asc' or 'desc'"),
    limit: int = Query(500, ge=1, le=2000, description="Maximum records to return"),
    db: Session = Depends(get_db),
) -> List[PriceRecordResponse]:
    """Retrieve actual observed agricultural mandi price records with multi-attribute filtering."""
    clean_crop_id = crop_id if isinstance(crop_id, int) else None
    clean_market_id = market_id if isinstance(market_id, int) else None
    clean_variety = variety if isinstance(variety, str) else None
    clean_state = state if isinstance(state, str) else None
    clean_category = category if isinstance(category, str) else None
    clean_search = search if isinstance(search, str) else None
    clean_start_date = start_date if isinstance(start_date, date) else None
    clean_end_date = end_date if isinstance(end_date, date) else None
    clean_sort_by = sort_by if isinstance(sort_by, str) else "date"
    clean_order = order if isinstance(order, str) else "desc"
    clean_limit = limit if isinstance(limit, int) else 500

    return price_service.get_prices(
        db,
        crop_id=clean_crop_id,
        market_id=clean_market_id,
        variety=clean_variety,
        state=clean_state,
        category=clean_category,
        search=clean_search,
        start_date=clean_start_date,
        end_date=clean_end_date,
        sort_by=clean_sort_by,
        order=clean_order,
        limit=clean_limit,
    )


@router.get("/trends", response_model=PriceTrendsResponse)
def get_price_trends(
    crop_id: Optional[int] = Query(None, description="Filter trends by crop ID"),
    market_id: Optional[int] = Query(None, description="Filter trends by market ID"),
    variety: Optional[str] = Query(None, description="Filter trends by variety"),
    start_date: Optional[date] = Query(None, description="Filter on or after YYYY-MM-DD"),
    end_date: Optional[date] = Query(None, description="Filter on or before YYYY-MM-DD"),
    db: Session = Depends(get_db),
) -> PriceTrendsResponse:
    """
    Retrieve aggregated chronological daily price trends.
    Groups by observation date with average modal, minimum, and maximum price points.
    """
    query = db.query(
        PriceRecord.observation_date,
        func.avg(PriceRecord.modal_price).label("avg_modal"),
        func.min(PriceRecord.min_price).label("min_p"),
        func.max(PriceRecord.max_price).label("max_p"),
        func.sum(PriceRecord.arrival_qty_tonnes).label("total_arrivals"),
        func.count(PriceRecord.id).label("record_count"),
    )

    crop_name = None
    market_name = None

    clean_crop_id = crop_id if isinstance(crop_id, int) else None
    clean_market_id = market_id if isinstance(market_id, int) else None
    clean_variety = variety if isinstance(variety, str) else None
    clean_start_date = start_date if isinstance(start_date, date) else None
    clean_end_date = end_date if isinstance(end_date, date) else None

    if clean_crop_id:
        query = query.filter(PriceRecord.crop_id == clean_crop_id)
        c = db.query(Crop).filter(Crop.id == clean_crop_id).first()
        if c:
            crop_name = c.name

    if clean_market_id:
        query = query.filter(PriceRecord.market_id == clean_market_id)
        m = db.query(Market).filter(Market.id == clean_market_id).first()
        if m:
            market_name = m.name

    if clean_variety and clean_variety.strip() and clean_variety.strip().lower() != "all":
        query = query.filter(PriceRecord.variety.ilike(clean_variety.strip()))

    if clean_start_date:
        query = query.filter(PriceRecord.observation_date >= clean_start_date)
    if clean_end_date:
        query = query.filter(PriceRecord.observation_date <= clean_end_date)

    query = query.group_by(PriceRecord.observation_date).order_by(PriceRecord.observation_date.asc())
    results = query.all()

    points = []
    arrivals_data_points = 0
    for obs_date, avg_modal, min_p, max_p, total_arrivals, count in results:
        arrivals_val = round(float(total_arrivals), 2) if total_arrivals is not None else None
        if arrivals_val is not None:
            arrivals_data_points += 1
        points.append(
            PriceTrendPoint(
                date=obs_date,
                modal_price=round(float(avg_modal), 2),
                min_price=round(float(min_p), 2),
                max_price=round(float(max_p), 2),
                arrival_qty_tonnes=arrivals_val,
                crop_name=crop_name,
                market_name=market_name,
                records_count=count,
            )
        )

    return PriceTrendsResponse(
        crop_id=clean_crop_id,
        crop_name=crop_name,
        market_id=clean_market_id,
        market_name=market_name,
        unit="INR/Quintal",
        total_data_points=len(points),
        arrivals_data_points=arrivals_data_points,
        has_arrival_data=arrivals_data_points > 0,
        trends=points,
    )


@router.post("", response_model=PriceRecordResponse, status_code=status.HTTP_201_CREATED)
def add_price(
    price_in: PriceRecordCreate,
    db: Session = Depends(get_db),
) -> PriceRecordResponse:
    """Record an observed agricultural mandi price."""
    created = price_service.create_price_record(db, price_in)
    return price_service.get_prices(db, crop_id=created.crop_id, market_id=created.market_id, limit=1)[0]
