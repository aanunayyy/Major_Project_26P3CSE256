from typing import List, Optional
from sqlalchemy.orm import Session
from app.models.crop import Crop
from app.models.price import PriceRecord
from app.schemas.crop import CropCreate


def get_all_crops(
    db: Session,
    category: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
) -> List[Crop]:
    query = db.query(Crop)
    if category and category.strip() and category.strip().lower() != "all":
        query = query.filter(Crop.category.ilike(category.strip()))
    return query.order_by(Crop.name.asc()).offset(skip).limit(limit).all()


def get_crop_by_id(db: Session, crop_id: int) -> Optional[Crop]:
    return db.query(Crop).filter(Crop.id == crop_id).first()


def get_all_categories(db: Session) -> List[str]:
    """Retrieve distinct agricultural crop categories."""
    results = (
        db.query(Crop.category)
        .filter(Crop.category.isnot(None))
        .distinct()
        .order_by(Crop.category.asc())
        .all()
    )
    return [r[0] for r in results if r[0]]


def get_crop_varieties(db: Session, crop_id: int) -> List[str]:
    """Retrieve distinct non-empty varieties recorded for a specific crop."""
    results = (
        db.query(PriceRecord.variety)
        .filter(
            PriceRecord.crop_id == crop_id,
            PriceRecord.variety.isnot(None),
            PriceRecord.variety != "",
        )
        .distinct()
        .order_by(PriceRecord.variety.asc())
        .all()
    )
    return [r[0].strip() for r in results if r[0] and r[0].strip()]


def create_crop(db: Session, crop_in: CropCreate) -> Crop:
    db_obj = Crop(
        name=crop_in.name.strip(),
        hindi_name=crop_in.hindi_name.strip() if crop_in.hindi_name else None,
        category=crop_in.category.strip() if crop_in.category else None,
        standard_unit=crop_in.standard_unit,
    )
    db.add(db_obj)
    db.commit()
    db.refresh(db_obj)
    return db_obj
