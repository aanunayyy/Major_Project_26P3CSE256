import json
import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.models.forecast import PriceForecast
from app.ml.trainer import slugify
from app.schemas.forecast import PriceForecastResponse, ForecastBatchResponse

logger = logging.getLogger(__name__)


class InsufficientDataError(ValueError):
    """Raised when a crop-market-variety series lacks sufficient historical observations."""


class MandiPriceForecastingService:
    """
    Forecasting service for supported crop-mandi combinations.
    Loads persisted estimators from models/ and generates multi-day forward projections
    with statistical uncertainty bounds.
    """

    def __init__(self, db: Session, model_dir: Optional[str] = None):
        self.db = db
        self.model_dir = Path(model_dir or settings.MODEL_DIR)

    def is_series_supported(
        self,
        crop: Crop,
        market: Market,
        variety: Optional[str] = None,
    ) -> Tuple[bool, Optional[Path], Optional[Path]]:
        """Checks if a persisted model artifact exists for given crop, market, and optional variety."""
        crop_slug = slugify(crop.name)
        market_slug = slugify(market.name)
        clean_variety = variety.strip() if variety and variety.strip() and variety.strip().lower() != "all" else None

        if clean_variety:
            v_slug = slugify(clean_variety)
            v_model = self.model_dir / f"{crop_slug}_{market_slug}__{v_slug}_model.joblib"
            v_meta = self.model_dir / f"{crop_slug}_{market_slug}__{v_slug}_meta.json"
            if v_model.is_file() and v_meta.is_file():
                return True, v_model, v_meta

        model_path = self.model_dir / f"{crop_slug}_{market_slug}_model.joblib"
        meta_path = self.model_dir / f"{crop_slug}_{market_slug}_meta.json"

        if model_path.is_file() and meta_path.is_file():
            if clean_variety:
                try:
                    with open(meta_path, "r", encoding="utf-8") as f:
                        meta = json.load(f)
                    meta_var = (meta.get("variety") or "").strip().lower()
                    if meta_var and meta_var != clean_variety.lower():
                        return False, None, None
                except Exception:
                    return False, None, None
            return True, model_path, meta_path
        return False, None, None

    def generate_forecast(
        self,
        crop_id: int,
        market_id: int,
        horizon_days: int = 7,
        persist_to_db: bool = True,
        variety: Optional[str] = None,
    ) -> ForecastBatchResponse:
        """
        Generates forward predictions for horizon_days days.
        Uses recursive autoregressive feature roll-forward without treating predictions as ground truth.
        """
        crop = self.db.query(Crop).filter(Crop.id == crop_id).first()
        market = self.db.query(Market).filter(Market.id == market_id).first()

        if not crop:
            raise ValueError(f"Crop with ID {crop_id} not found.")
        if not market:
            raise ValueError(f"Market with ID {market_id} not found.")

        clean_variety = variety.strip() if variety and variety.strip() and variety.strip().lower() != "all" else None

        count_query = self.db.query(PriceRecord).filter(
            PriceRecord.crop_id == crop_id, PriceRecord.market_id == market_id
        )
        if clean_variety:
            count_query = count_query.filter(PriceRecord.variety.ilike(clean_variety))
        count = count_query.count()

        if clean_variety and count == 0:
            raise InsufficientDataError(
                f"No historical price records found for '{crop.name}' ({clean_variety}) at '{market.name}'."
            )

        # Check model availability
        supported, model_path, meta_path = self.is_series_supported(crop, market, variety=clean_variety)
        if not supported:
            if count >= 40:
                from app.ml.trainer import PriceModelTrainer
                trainer = PriceModelTrainer(self.db, model_dir=str(self.model_dir))
                trainer.train_and_evaluate(crop_id, market_id, variety=clean_variety, horizon_days=horizon_days)
                supported, model_path, meta_path = self.is_series_supported(crop, market, variety=clean_variety)

            if not supported:
                raise InsufficientDataError(
                    f"Insufficient historical data for '{crop.name}'{f' ({clean_variety})' if clean_variety else ''} at '{market.name}'. "
                    f"Available historical records: {count} (minimum 40 required to generate reliable forecasts)."
                )

        # Load model and metadata (auto-retrain cleanly if binary artifact is incompatible across platforms)
        try:
            model = joblib.load(model_path)
        except Exception as load_err:
            logger.warning("Failed loading %s (%s); retraining series cleanly...", model_path.name, load_err)
            from app.ml.trainer import PriceModelTrainer
            trainer = PriceModelTrainer(self.db, model_dir=str(self.model_dir))
            trainer.train_and_evaluate(crop_id, market_id, variety=clean_variety, horizon_days=horizon_days)
            supported, model_path, meta_path = self.is_series_supported(crop, market, variety=clean_variety)
            model = joblib.load(model_path)

        with open(meta_path, "r", encoding="utf-8") as f:
            metadata = json.load(f)

        test_rmse = metadata.get("rmse", 50.0)
        model_name = metadata.get("model_name", "HistGradientBoostingRegressor")
        model_version = metadata.get("model_version", "v1.0")
        target_variety = clean_variety or metadata.get("variety")

        # Fetch recent historical price records strictly matching the model's variety
        recent_query = self.db.query(PriceRecord).filter(
            PriceRecord.crop_id == crop_id, PriceRecord.market_id == market_id
        )
        if target_variety:
            variety_records = (
                recent_query.filter(PriceRecord.variety.ilike(target_variety))
                .order_by(PriceRecord.observation_date.desc())
                .limit(30)
                .all()
            )
            if clean_variety or len(variety_records) >= 15:
                recent_records = variety_records
            else:
                recent_records = recent_query.order_by(PriceRecord.observation_date.desc()).limit(30).all()
        else:
            recent_records = recent_query.order_by(PriceRecord.observation_date.desc()).limit(30).all()

        if len(recent_records) < 15:
            raise InsufficientDataError(
                f"Insufficient recent observations ({len(recent_records)} found, minimum 15 required) to construct lag state for {crop.name}"
                f"{f' ({target_variety})' if target_variety else ''} at {market.name}."
            )

        # Chronological order
        recent_records = sorted(recent_records, key=lambda x: x.observation_date)
        last_observed_date = recent_records[-1].observation_date
        generation_time = datetime.now(timezone.utc)

        # Seed price buffer
        history_prices = [r.modal_price for r in recent_records]
        last_spread = recent_records[-1].max_price - recent_records[-1].min_price
        last_arrivals = recent_records[-1].arrival_qty_tonnes or 20.0

        forecast_responses: List[PriceForecastResponse] = []
        forecast_entities_to_insert: List[PriceForecast] = []

        # Multi-step autoregressive roll forward
        simulated_prices = list(history_prices)
        current_date = last_observed_date

        for step in range(1, horizon_days + 1):
            target_date = current_date + timedelta(days=step)
            # Skip Sundays (mandis closed)
            if target_date.weekday() == 6:
                target_date += timedelta(days=1)

            # Compute features from simulated history (simulated_prices[-1] is t-1, [-2] is t-2, etc.)
            lag_1 = simulated_prices[-1]
            lag_2 = simulated_prices[-2] if len(simulated_prices) >= 2 else lag_1
            lag_3 = simulated_prices[-3] if len(simulated_prices) >= 3 else lag_2
            lag_7 = simulated_prices[-7] if len(simulated_prices) >= 7 else lag_1
            lag_14 = simulated_prices[-14] if len(simulated_prices) >= 14 else lag_7

            roll_7 = float(np.mean(simulated_prices[-7:]))
            roll_std_7 = float(np.std(simulated_prices[-7:]))
            roll_14 = float(np.mean(simulated_prices[-14:]))

            features = np.array([
                lag_1,
                lag_2,
                lag_3,
                lag_7,
                lag_14,
                roll_7,
                roll_std_7,
                roll_14,
                target_date.weekday(),
                target_date.month,
                target_date.timetuple().tm_yday,
                last_arrivals,
                last_spread,
            ]).reshape(1, -1)

            # Predict
            pred_price = float(model.predict(features)[0])
            pred_price = round(max(10.0, pred_price), 1)

            # Dynamic prediction interval based on forecast horizon compound uncertainty
            # Uncertainty scales with sqrt(step) as is standard in multi-step forecast error propagation
            step_uncertainty = 1.96 * test_rmse * np.sqrt(step) * 0.45
            lower_bound = round(max(0.0, pred_price - step_uncertainty), 1)
            upper_bound = round(pred_price + step_uncertainty, 1)

            # Add to buffer for next step
            simulated_prices.append(pred_price)

            forecast_item = PriceForecastResponse(
                id=step, # temporary ID
                crop_id=crop.id,
                crop_name=crop.name,
                market_id=market.id,
                market_name=market.name,
                forecast_date=target_date,
                predicted_modal_price=pred_price,
                confidence_lower=lower_bound,
                confidence_upper=upper_bound,
                model_version=model_version,
                model_name=model_name,
                generated_at=generation_time,
            )
            forecast_responses.append(forecast_item)

            if persist_to_db:
                forecast_entities_to_insert.append(
                    PriceForecast(
                        crop_id=crop.id,
                        market_id=market.id,
                        forecast_date=target_date,
                        predicted_modal_price=pred_price,
                        confidence_lower=lower_bound,
                        confidence_upper=upper_bound,
                        model_version=model_version,
                        model_name=model_name,
                        generated_at=generation_time,
                    )
                )

        if persist_to_db and forecast_entities_to_insert:
            # Clear old forecasts for this crop & market to avoid stale predictions
            self.db.query(PriceForecast).filter(
                PriceForecast.crop_id == crop.id, PriceForecast.market_id == market.id
            ).delete()
            self.db.add_all(forecast_entities_to_insert)
            self.db.commit()

        return ForecastBatchResponse(
            crop_id=crop.id,
            crop_name=crop.name,
            market_id=market.id,
            market_name=market.name,
            model_name=model_name,
            model_version=model_version,
            generated_at=generation_time,
            horizon_days=horizon_days,
            forecasts=forecast_responses,
        )
