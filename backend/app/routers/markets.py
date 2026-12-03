from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.market import MarketCreate, MarketResponse
from app.services import market_service

router = APIRouter(prefix="/markets", tags=["Markets"])


@router.get("/states", response_model=List[str])
def list_states(
    crop_id: Optional[int] = Query(None, description="Filter states by crop ID"),
    variety: Optional[str] = Query(None, description="Filter states by variety"),
    category: Optional[str] = Query(None, description="Filter states by crop category"),
    db: Session = Depends(get_db),
) -> List[str]:
    """Retrieve all distinct states with agricultural mandis, optionally filtered by crop/variety/category."""
    clean_crop_id = crop_id if isinstance(crop_id, int) else None
    clean_variety = variety if isinstance(variety, str) else None
    clean_category = category if isinstance(category, str) else None
    return market_service.get_all_states(
        db, crop_id=clean_crop_id, variety=clean_variety, category=clean_category
    )


@router.get("", response_model=List[MarketResponse])
def list_markets(
    state: Optional[str] = Query(None, description="Filter by Indian State"),
    crop_id: Optional[int] = Query(None, description="Filter by crop availability"),
    variety: Optional[str] = Query(None, description="Filter by variety availability"),
    category: Optional[str] = Query(None, description="Filter by crop category"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> List[MarketResponse]:
    """Retrieve available agricultural markets/mandis, with optional state, crop, variety, and category filters."""
    clean_state = state if isinstance(state, str) else None
    clean_crop_id = crop_id if isinstance(crop_id, int) else None
    clean_variety = variety if isinstance(variety, str) else None
    clean_category = category if isinstance(category, str) else None
    clean_skip = skip if isinstance(skip, int) else 0
    clean_limit = limit if isinstance(limit, int) else 100

    return market_service.get_all_markets(
        db,
        state=clean_state,
        crop_id=clean_crop_id,
        variety=clean_variety,
        category=clean_category,
        skip=clean_skip,
        limit=clean_limit,
    )


@router.post("", response_model=MarketResponse, status_code=status.HTTP_201_CREATED)
def add_market(
    market_in: MarketCreate,
    db: Session = Depends(get_db),
) -> MarketResponse:
    """Register a new agricultural market."""
    return market_service.create_market(db, market_in)
