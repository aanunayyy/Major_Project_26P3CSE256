from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.schemas.insight import SummaryInsightResponse


def get_summary_insights(db: Session) -> SummaryInsightResponse:
    total_crops = db.query(func.count(Crop.id)).scalar() or 0
    total_markets = db.query(func.count(Market.id)).scalar() or 0
    total_price_records = db.query(func.count(PriceRecord.id)).scalar() or 0

    if total_price_records == 0:
        return SummaryInsightResponse(
            total_crops=total_crops,
            total_markets=total_markets,
            total_price_records=0,
            earliest_date=None,
            latest_date=None,
            average_modal_price=None,
            min_observed_price=None,
            max_observed_price=None,
            sample_highest_priced=None,
            sample_lowest_priced=None,
            status="empty",
            message="No price records currently recorded. Historical data ingestion scheduled for Phase 2.",
        )

    # Compute aggregates from actual records
    stats = db.query(
        func.min(PriceRecord.observation_date),
        func.max(PriceRecord.observation_date),
        func.avg(PriceRecord.modal_price),
        func.min(PriceRecord.min_price),
        func.max(PriceRecord.max_price),
    ).first()

    earliest_date = stats[0]
    latest_date = stats[1]
    avg_modal = round(float(stats[2]), 2) if stats[2] is not None else None
    min_obs = round(float(stats[3]), 2) if stats[3] is not None else None
    max_obs = round(float(stats[4]), 2) if stats[4] is not None else None

    # Highest modal record
    highest_record = (
        db.query(PriceRecord, Crop.name, Market.name)
        .join(Crop, PriceRecord.crop_id == Crop.id)
        .join(Market, PriceRecord.market_id == Market.id)
        .order_by(PriceRecord.modal_price.desc())
        .first()
    )
    sample_highest = None
    if highest_record:
        p, c_name, m_name = highest_record
        sample_highest = {
            "crop": c_name,
            "market": m_name,
            "modal_price": p.modal_price,
            "date": str(p.observation_date),
        }

    # Lowest modal record
    lowest_record = (
        db.query(PriceRecord, Crop.name, Market.name)
        .join(Crop, PriceRecord.crop_id == Crop.id)
        .join(Market, PriceRecord.market_id == Market.id)
        .order_by(PriceRecord.modal_price.asc())
        .first()
    )
    sample_lowest = None
    if lowest_record:
        p, c_name, m_name = lowest_record
        sample_lowest = {
            "crop": c_name,
            "market": m_name,
            "modal_price": p.modal_price,
            "date": str(p.observation_date),
        }

    return SummaryInsightResponse(
        total_crops=total_crops,
        total_markets=total_markets,
        total_price_records=total_price_records,
        earliest_date=earliest_date,
        latest_date=latest_date,
        average_modal_price=avg_modal,
        min_observed_price=min_obs,
        max_observed_price=max_obs,
        sample_highest_priced=sample_highest,
        sample_lowest_priced=sample_lowest,
        status="active",
        message="Market insights computed from real database records.",
    )
