from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.crop import CropCreate, CropResponse
from app.services import crop_service

router = APIRouter(prefix="/crops", tags=["Crops"])


@router.get("/categories", response_model=List[str])
def list_categories(db: Session = Depends(get_db)) -> List[str]:
    """Retrieve distinct agricultural crop categories (Cereal, Pulse, Oilseed, etc.)."""
    return crop_service.get_all_categories(db)


@router.get("/{crop_id}/varieties", response_model=List[str])
def list_crop_varieties(
    crop_id: int,
    db: Session = Depends(get_db),
) -> List[str]:
    """Retrieve distinct varieties recorded for a specific crop ID."""
    crop = crop_service.get_crop_by_id(db, crop_id)
    if not crop:
        raise HTTPException(status_code=404, detail=f"Crop with ID {crop_id} not found")
    return crop_service.get_crop_varieties(db, crop_id)


@router.get("", response_model=List[CropResponse])
def list_crops(
    category: Optional[str] = Query(None, description="Filter crops by category"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> List[CropResponse]:
    """Retrieve available agricultural crops, optionally filtered by category."""
    clean_cat = category if isinstance(category, str) else None
    clean_skip = skip if isinstance(skip, int) else 0
    clean_limit = limit if isinstance(limit, int) else 100
    return crop_service.get_all_crops(db, category=clean_cat, skip=clean_skip, limit=clean_limit)


@router.post("", response_model=CropResponse, status_code=status.HTTP_201_CREATED)
def add_crop(
    crop_in: CropCreate,
    db: Session = Depends(get_db),
) -> CropResponse:
    """Register a new crop commodity."""
    from app.models.crop import Crop
    if db.query(Crop).filter(Crop.name.ilike(crop_in.name.strip())).first():
        raise HTTPException(status_code=400, detail="Crop with this name already exists")
    return crop_service.create_crop(db, crop_in)
