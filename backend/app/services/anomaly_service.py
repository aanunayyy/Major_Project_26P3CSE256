import logging
from typing import List, Optional
import numpy as np
import pandas as pd
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.schemas.market_comparison import AnomalyAnalysisResponse, AnomalyItem

logger = logging.getLogger(__name__)


class PriceAnomalyDetectionService:
    """
    Identifies statistical price irregularities using rolling Median Absolute Deviation (MAD).
    Flags statistical price deviations without claiming external causality.
    """

    def __init__(self, db: Session):
        self.db = db

    def detect_anomalies(
        self,
        crop_id: int,
        market_id: int,
        window_size: int = 21,
        z_threshold: float = 2.5,
        variety: Optional[str] = None,
    ) -> AnomalyAnalysisResponse:
        crop = self.db.query(Crop).filter(Crop.id == crop_id).first()
        market = self.db.query(Market).filter(Market.id == market_id).first()

        if not crop:
            raise ValueError(f"Crop #{crop_id} not found.")
        if not market:
            raise ValueError(f"Market #{market_id} not found.")

        clean_variety = variety.strip() if isinstance(variety, str) and variety.strip() and variety.strip().lower() != "all" else None

        # Fetch chronological daily modal prices (isolated by variety when specified,
        # or daily averaged per date so coexisting varieties never trigger false interleaved spikes)
        daily_query = self.db.query(
            PriceRecord.observation_date,
            func.avg(PriceRecord.modal_price).label("avg_modal"),
        ).filter(PriceRecord.crop_id == crop_id, PriceRecord.market_id == market_id)

        if clean_variety:
            daily_query = daily_query.filter(PriceRecord.variety.ilike(clean_variety))

        records = (
            daily_query.group_by(PriceRecord.observation_date)
            .order_by(PriceRecord.observation_date.asc())
            .all()
        )

        methodology = (
            f"Rolling Median Absolute Deviation (MAD) over a {window_size}-observation window. "
            f"Threshold: Modified Z-score >= {z_threshold}. Statistical deviations reflect numerical divergence "
            f"from recent local mandi trend and do not independently prove external causal factors."
        )

        if len(records) < window_size:
            return AnomalyAnalysisResponse(
                crop_id=crop.id,
                crop_name=crop.name,
                market_id=market.id,
                market_name=market.name,
                total_records_analyzed=len(records),
                anomalies_detected_count=0,
                total_anomalies_detected=0,
                status="insufficient_baseline",
                anomalies=[],
                methodology=methodology,
            )

        anomalies: List[AnomalyItem] = []

        prices = [round(float(r[1]), 2) for r in records]
        dates = [r[0] for r in records]

        # Rolling window MAD calculation
        for i in range(window_size, len(prices)):
            window = prices[i - window_size : i]
            current_price = prices[i]
            obs_date = dates[i]

            median_val = float(np.median(window))
            abs_devs = np.abs(np.array(window) - median_val)
            mad = float(np.median(abs_devs))
            diff = current_price - median_val

            if mad < 1e-4:
                # Virtually no dispersion in window (e.g. constant prices)
                if abs(diff) < 1.0:
                    continue
                # If window has zero dispersion but current price jumped, mark as statistical deviation
                mod_z = 10.0 if diff > 0 else -10.0
            else:
                # Modified Z-score (Boris Iglewicz and David Hoaglin formula: 0.6745 * (x - median) / MAD)
                mod_z = (0.6745 * diff) / mad

            if abs(mod_z) >= z_threshold:
                alert_type = "Statistical Spike" if mod_z > 0 else "Statistical Dip"
                a_type = "SPIKE" if mod_z > 0 else "DROP"
                severity = "Severe" if abs(mod_z) >= 3.5 else "Moderate"
                explanation = (
                    f"Observed price ₹{current_price:.2f}/Qtl diverges by ₹{diff:+.2f}/Qtl "
                    f"from the 21-day median baseline of ₹{median_val:.2f}/Qtl "
                    f"(Modified Z-Score: {mod_z:.2f})."
                )
                anomalies.append(
                    AnomalyItem(
                        observation_date=obs_date,
                        modal_price=current_price,
                        window_median_price=round(median_val, 2),
                        absolute_deviation=round(abs(diff), 2),
                        modified_z_score=round(float(mod_z), 2),
                        alert_type=alert_type,
                        severity=severity,
                        explanation=explanation,
                        actual_modal_price=current_price,
                        rolling_median=round(median_val, 2),
                        anomaly_type=a_type,
                    )
                )

        return AnomalyAnalysisResponse(
            crop_id=crop.id,
            crop_name=crop.name,
            market_id=market.id,
            market_name=market.name,
            total_records_analyzed=len(records),
            anomalies_detected_count=len(anomalies),
            total_anomalies_detected=len(anomalies),
            status="analyzed",
            anomalies=anomalies,
            methodology=methodology,
        )
