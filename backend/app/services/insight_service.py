from typing import Dict, List
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.schemas.insight import (
    AnalystDashboardResponse,
    InterMandiSpreadItem,
    StatePriceAggregate,
    SummaryInsightResponse,
    VolatilityAuditItem,
)
from app.services.anomaly_service import PriceAnomalyDetectionService
from app.services.risk_service import MarketRiskAnalysisService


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


def _compute_state_aggregates(db: Session) -> List[StatePriceAggregate]:
    """Aggregate modal price stats and active mandi/record counts by state."""
    rows = (
        db.query(
            Market.state,
            func.avg(PriceRecord.modal_price),
            func.min(PriceRecord.min_price),
            func.max(PriceRecord.max_price),
            func.count(func.distinct(Market.id)),
            func.count(PriceRecord.id),
        )
        .join(Market, PriceRecord.market_id == Market.id)
        .group_by(Market.state)
        .order_by(func.avg(PriceRecord.modal_price).desc())
        .all()
    )
    return [
        StatePriceAggregate(
            state=state_name,
            avg_price=round(float(avg_p), 2),
            min_price=round(float(min_p), 2),
            max_price=round(float(max_p), 2),
            markets_count=mkt_cnt,
            records_count=rec_cnt,
        )
        for state_name, avg_p, min_p, max_p, mkt_cnt, rec_cnt in rows
    ]


def _compute_inter_mandi_spreads(db: Session) -> List[InterMandiSpreadItem]:
    """
    Compute latest observed inter-mandi gross spreads per commodity using
    daily average modal price on each mandi's latest observation date.
    """
    latest_subq = (
        db.query(
            PriceRecord.crop_id.label("crop_id"),
            PriceRecord.market_id.label("market_id"),
            func.max(PriceRecord.observation_date).label("latest_date"),
        )
        .group_by(PriceRecord.crop_id, PriceRecord.market_id)
        .subquery()
    )

    latest_rows = (
        db.query(
            Crop.id,
            Crop.name,
            Market.name,
            Market.state,
            latest_subq.c.latest_date,
            func.avg(PriceRecord.modal_price),
        )
        .join(latest_subq, (PriceRecord.crop_id == latest_subq.c.crop_id) & (PriceRecord.market_id == latest_subq.c.market_id) & (PriceRecord.observation_date == latest_subq.c.latest_date))
        .join(Crop, PriceRecord.crop_id == Crop.id)
        .join(Market, PriceRecord.market_id == Market.id)
        .group_by(Crop.id, Crop.name, Market.id, Market.name, Market.state, latest_subq.c.latest_date)
        .all()
    )

    by_crop: Dict[int, List[tuple]] = {}
    for c_id, c_name, m_name, m_state, obs_date, avg_modal in latest_rows:
        by_crop.setdefault(c_id, []).append((c_name, m_name, m_state, obs_date, round(float(avg_modal), 2)))

    spreads: List[InterMandiSpreadItem] = []
    for c_id, entries in by_crop.items():
        if len(entries) < 2:
            continue
        sorted_entries = sorted(entries, key=lambda x: x[4])
        low = sorted_entries[0]
        high = sorted_entries[-1]
        diff = round(high[4] - low[4], 2)
        if diff <= 0:
            continue
        spreads.append(
            InterMandiSpreadItem(
                crop_id=c_id,
                crop_name=high[0],
                high_market_name=high[1],
                high_market_state=high[2],
                high_price=high[4],
                high_date=high[3],
                low_market_name=low[1],
                low_market_state=low[2],
                low_price=low[4],
                low_date=low[3],
                spread=diff,
                markets_compared=len(entries),
            )
        )

    spreads.sort(key=lambda item: item.spread, reverse=True)
    return spreads


def _compute_volatility_audit(db: Session) -> List[VolatilityAuditItem]:
    """Evaluate 30-day volatility and 21-day MAD anomalies across active crop-mandi series."""
    series_rows = (
        db.query(
            PriceRecord.crop_id,
            Crop.name,
            PriceRecord.market_id,
            Market.name,
            Market.state,
        )
        .join(Crop, PriceRecord.crop_id == Crop.id)
        .join(Market, PriceRecord.market_id == Market.id)
        .distinct()
        .all()
    )

    risk_service = MarketRiskAnalysisService(db)
    anomaly_service = PriceAnomalyDetectionService(db)
    audit_items: List[VolatilityAuditItem] = []

    for c_id, c_name, m_id, m_name, m_state in series_rows:
        risk = risk_service.evaluate_market_risk(crop_id=c_id, market_id=m_id, window_days=30)
        anom = anomaly_service.detect_anomalies(crop_id=c_id, market_id=m_id, window_size=21)
        audit_items.append(
            VolatilityAuditItem(
                crop_id=c_id,
                crop_name=c_name,
                market_id=m_id,
                market_name=m_name,
                market_state=m_state,
                observations_count=risk.observations_count,
                volatility_cv_pct=risk.coefficient_of_variation_pct,
                std_dev_price=risk.std_dev_price,
                mean_price=risk.mean_price,
                risk_level=(risk.risk_level or "LOW") if risk.status == "evaluated" else "INSUFFICIENT_DATA",
                anomalies_count=anom.anomalies_detected_count,
                anomaly_status=anom.status,
                status=risk.status,
            )
        )

    audit_items.sort(
        key=lambda item: (
            0 if item.status == "evaluated" else 1,
            -(item.volatility_cv_pct or 0.0),
            -item.anomalies_count,
        )
    )
    return audit_items


def get_analyst_dashboard_insights(db: Session) -> AnalystDashboardResponse:
    """Compute platform-wide analytical aggregates directly from genuine database records."""
    counts = (
        db.query(
            func.count(func.distinct(PriceRecord.crop_id)),
            func.count(func.distinct(PriceRecord.market_id)),
            func.count(func.distinct(Market.state)),
            func.count(func.distinct(Crop.category)),
            func.count(PriceRecord.id),
            func.avg(PriceRecord.modal_price),
        )
        .join(Crop, PriceRecord.crop_id == Crop.id)
        .join(Market, PriceRecord.market_id == Market.id)
        .first()
    )

    total_records = counts[4] or 0 if counts else 0
    if total_records == 0:
        return AnalystDashboardResponse(
            active_crops_count=0,
            active_markets_count=0,
            active_states_count=0,
            categories_count=0,
            total_price_records=0,
            average_modal_price=None,
            state_aggregates=[],
            inter_mandi_spreads=[],
            volatility_audit=[],
            status="empty",
            message="No historical price records available for analyst aggregation.",
        )

    return AnalystDashboardResponse(
        active_crops_count=counts[0] or 0,
        active_markets_count=counts[1] or 0,
        active_states_count=counts[2] or 0,
        categories_count=counts[3] or 0,
        total_price_records=total_records,
        average_modal_price=round(float(counts[5]), 2) if counts[5] is not None else None,
        state_aggregates=_compute_state_aggregates(db),
        inter_mandi_spreads=_compute_inter_mandi_spreads(db),
        volatility_audit=_compute_volatility_audit(db),
        status="active",
        message="Analyst dashboard analytics computed from real database records.",
    )
