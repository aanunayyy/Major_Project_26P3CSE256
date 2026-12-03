from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.insight import AnalystDashboardResponse, SummaryInsightResponse
from app.schemas.market_comparison import AnomalyAnalysisResponse
from app.services import insight_service
from app.services.anomaly_service import PriceAnomalyDetectionService

router = APIRouter(prefix="/insights", tags=["Insights & Anomalies"])


@router.get("/summary", response_model=SummaryInsightResponse)
def get_insights_summary(
    db: Session = Depends(get_db),
) -> SummaryInsightResponse:
    """
    Returns aggregate insights calculated strictly from records currently in the database.
    If no records exist, returns an empty structured state rather than fabricated numbers.
    """
    return insight_service.get_summary_insights(db)


@router.get("/analyst", response_model=AnalystDashboardResponse)
def get_analyst_insights(
    db: Session = Depends(get_db),
) -> AnalystDashboardResponse:
    """
    Returns real platform-wide analytics for the Market Analyst Dashboard:
    state-level averages, latest inter-mandi spreads, and 30d volatility + MAD anomaly audits.
    """
    return insight_service.get_analyst_dashboard_insights(db)


@router.get("/anomalies", response_model=AnomalyAnalysisResponse)
def detect_price_anomalies(
    crop_id: int = Query(..., description="Crop ID to analyze"),
    market_id: int = Query(..., description="Market ID to analyze"),
    window_size: int = Query(21, ge=7, le=90, description="Rolling historical window size"),
    z_threshold: float = Query(2.5, ge=1.5, le=5.0, description="Modified Z-score threshold"),
    variety: Optional[str] = Query(None, description="Optional variety name"),
    db: Session = Depends(get_db),
) -> AnomalyAnalysisResponse:
    """
    Detect statistical price anomalies using rolling Median Absolute Deviation (MAD).
    Identifies sudden price spikes and dips without claiming unverified external causes.
    """
    service = PriceAnomalyDetectionService(db)
    clean_variety = variety if isinstance(variety, str) else None
    try:
        return service.detect_anomalies(
            crop_id=crop_id,
            market_id=market_id,
            window_size=window_size,
            z_threshold=z_threshold,
            variety=clean_variety,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Anomaly detection error: {str(e)}",
        )
