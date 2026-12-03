import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error, r2_score
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.session import SessionLocal
from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.models.model_metric import ModelMetric
from app.ml.feature_extractor import build_time_series_features, FEATURE_COLUMNS
from app.schemas.admin import ModelTrainResponse

logger = logging.getLogger(__name__)


def slugify(text: str) -> str:
    """Create clean filesystem slug."""
    text = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower())
    return text.strip("_")


def calculate_mape_safely(y_true: np.ndarray, y_pred: np.ndarray, epsilon: float = 1e-4) -> float:
    """
    Calculate Mean Absolute Percentage Error (MAPE).
    Filters out or guards zero/near-zero values to satisfy mathematical assumptions.
    """
    y_true_arr = np.asarray(y_true, dtype=float)
    y_pred_arr = np.asarray(y_pred, dtype=float)

    mask = np.abs(y_true_arr) > epsilon
    if not np.any(mask):
        return 0.0
    return float(np.mean(np.abs((y_true_arr[mask] - y_pred_arr[mask]) / y_true_arr[mask])) * 100.0)


class PriceModelTrainer:
    """
    Trains, validates, and serializes agricultural commodity price forecasting models.
    Enforces chronological splitting and benchmarks against naive baselines.
    """

    def __init__(self, db: Session, model_dir: Optional[str] = None):
        self.db = db
        self.model_dir = Path(model_dir or settings.MODEL_DIR)
        self.model_dir.mkdir(parents=True, exist_ok=True)

    def get_target_variety(self, crop_id: int, market_id: int, variety: Optional[str] = None) -> Optional[str]:
        if variety and variety.strip() and variety.strip().lower() != "all":
            return variety.strip()
        dominant = (
            self.db.query(PriceRecord.variety, func.count(PriceRecord.id))
            .filter(PriceRecord.crop_id == crop_id, PriceRecord.market_id == market_id)
            .group_by(PriceRecord.variety)
            .order_by(func.count(PriceRecord.id).desc())
            .first()
        )
        return dominant[0] if dominant else None

    def get_artifact_paths(
        self,
        crop_name: str,
        market_name: str,
        variety: Optional[str] = None,
        dominant_variety: Optional[str] = None,
    ) -> Tuple[Path, Path]:
        crop_slug = slugify(crop_name)
        market_slug = slugify(market_name)
        use_variety_suffix = (
            bool(variety and variety.strip() and variety.strip().lower() != "all")
            and bool(dominant_variety)
            and variety.strip().lower() != dominant_variety.strip().lower()
        )
        if use_variety_suffix:
            variety_slug = slugify(variety)
            return (
                self.model_dir / f"{crop_slug}_{market_slug}__{variety_slug}_model.joblib",
                self.model_dir / f"{crop_slug}_{market_slug}__{variety_slug}_meta.json",
            )
        return (
            self.model_dir / f"{crop_slug}_{market_slug}_model.joblib",
            self.model_dir / f"{crop_slug}_{market_slug}_meta.json",
        )

    def fetch_series_data(self, crop_id: int, market_id: int, variety: Optional[str] = None) -> pd.DataFrame:
        """Fetch historical records for target crop and market sorted chronologically.
        Filters by specific variety or automatically selects the dominant variety
        to avoid mixing price histories of distinct varieties/crops.
        """
        target_variety = self.get_target_variety(crop_id, market_id, variety)
        query = (
            self.db.query(PriceRecord)
            .filter(PriceRecord.crop_id == crop_id, PriceRecord.market_id == market_id)
        )
        if target_variety:
            query = query.filter(PriceRecord.variety.ilike(target_variety))

        records = query.order_by(PriceRecord.observation_date.asc()).all()
        if not records:
            return pd.DataFrame()

        rows = []
        for r in records:
            rows.append({
                "observation_date": r.observation_date,
                "modal_price": r.modal_price,
                "min_price": r.min_price,
                "max_price": r.max_price,
                "arrival_qty_tonnes": r.arrival_qty_tonnes,
            })
        return pd.DataFrame(rows)

    def train_and_evaluate(
        self,
        crop_id: int,
        market_id: int,
        variety: Optional[str] = None,
        horizon_days: int = 7,
        model_type: str = "hist_gradient_boosting",
        test_ratio: float = 0.20,
    ) -> ModelTrainResponse:
        """
        Executes strict time-series train/test split, fits regressor, evaluates against baseline,
        and saves model artifact.
        """
        crop = self.db.query(Crop).filter(Crop.id == crop_id).first()
        market = self.db.query(Market).filter(Market.id == market_id).first()

        if not crop or not market:
            raise ValueError(f"Crop #{crop_id} or Market #{market_id} does not exist.")

        dominant_variety = self.get_target_variety(crop_id, market_id, None)
        target_variety = self.get_target_variety(crop_id, market_id, variety)
        raw_df = self.fetch_series_data(crop_id, market_id, variety=target_variety)
        if len(raw_df) < 40:
            raise ValueError(
                f"Insufficient historical data for {crop.name} ({target_variety}) at {market.name}. "
                f"Requires at least 40 observations, but found {len(raw_df)}."
            )

        # 1. Feature Engineering (Strictly past information)
        feature_df, feature_cols = build_time_series_features(
            raw_df, target_col="modal_price", horizon=1
        )
        if len(feature_df) < 30:
            raise ValueError("Too few samples remaining after time-series lag feature extraction.")

        # 2. Strict Chronological Split (No random splitting!)
        split_idx = int(len(feature_df) * (1.0 - test_ratio))
        train_df = feature_df.iloc[:split_idx].copy()
        test_df = feature_df.iloc[split_idx:].copy()

        X_train = train_df[feature_cols].values
        y_train = train_df["target"].values

        X_test = test_df[feature_cols].values
        y_test = test_df["target"].values

        # 3. Baseline 1: Naive (Previous observed modal price, lag_1)
        y_pred_naive = test_df["lag_1"].values
        baseline_mae = float(mean_absolute_error(y_test, y_pred_naive))
        baseline_rmse = float(root_mean_squared_error(y_test, y_pred_naive))
        baseline_mape = calculate_mape_safely(y_test, y_pred_naive)

        # 4. Fit Candidate Regressor
        model_version = f"v1.0-{model_type}"
        if model_type == "random_forest":
            model = RandomForestRegressor(
                n_estimators=100, max_depth=8, random_state=42, n_jobs=-1
            )
            model_name = "RandomForestRegressor"
        else:
            model = HistGradientBoostingRegressor(
                max_iter=150, max_depth=6, random_state=42
            )
            model_name = "HistGradientBoostingRegressor"

        model.fit(X_train, y_train)

        # 5. Evaluate Candidate Model on Holdout Test Set
        y_pred = model.predict(X_test)
        mae = float(mean_absolute_error(y_test, y_pred))
        rmse = float(root_mean_squared_error(y_test, y_pred))
        mape = calculate_mape_safely(y_test, y_pred)
        r2 = float(r2_score(y_test, y_pred))

        # 6. Save Model Artifact & Metadata
        artifact_path, meta_path = self.get_artifact_paths(
            crop.name, market.name, variety=target_variety, dominant_variety=dominant_variety
        )

        joblib.dump(model, artifact_path)

        metadata = {
            "model_name": model_name,
            "model_version": model_version,
            "crop_id": crop.id,
            "crop_name": crop.name,
            "variety": target_variety,
            "market_id": market.id,
            "market_name": market.name,
            "horizon_days": horizon_days,
            "features_used": feature_cols,
            "train_samples": int(len(train_df)),
            "test_samples": int(len(test_df)),
            "train_start_date": str(train_df["observation_date"].min().date()),
            "train_end_date": str(train_df["observation_date"].max().date()),
            "test_start_date": str(test_df["observation_date"].min().date()),
            "test_end_date": str(test_df["observation_date"].max().date()),
            "mae": mae,
            "rmse": rmse,
            "mape": mape,
            "baseline_mae": baseline_mae,
            "baseline_rmse": baseline_rmse,
            "baseline_mape": baseline_mape,
            "r2_score": r2,
            "trained_at": datetime.now(timezone.utc).isoformat(),
        }

        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2)

        # 7. Record Metrics in Database
        db_metric = ModelMetric(
            model_name=model_name,
            model_version=model_version,
            crop_name=crop.name,
            market_name=market.name,
            crop_id=crop.id,
            market_id=market.id,
            horizon_days=horizon_days,
            train_samples=int(len(train_df)),
            test_samples=int(len(test_df)),
            mae=mae,
            rmse=rmse,
            mape=mape,
            baseline_mae=baseline_mae,
            baseline_rmse=baseline_rmse,
            baseline_mape=baseline_mape,
            r2_score=r2,
            features_used=f"variety:{target_variety};" + ",".join(feature_cols),
        )
        self.db.add(db_metric)
        self.db.commit()

        logger.info(
            "Trained %s for %s @ %s -> MAE: %.2f (Baseline: %.2f), RMSE: %.2f",
            model_name, crop.name, market.name, mae, baseline_mae, rmse
        )

        return ModelTrainResponse(
            model_name=model_name,
            model_version=model_version,
            crop_name=crop.name,
            market_name=market.name,
            horizon_days=horizon_days,
            train_samples=int(len(train_df)),
            test_samples=int(len(test_df)),
            mae=mae,
            rmse=rmse,
            mape=mape,
            baseline_mae=baseline_mae,
            baseline_rmse=baseline_rmse,
            baseline_mape=baseline_mape,
            r2_score=r2,
            features_used=feature_cols,
            artifact_path=str(artifact_path),
            status="success",
            message=f"Model trained successfully. Test MAE: ₹{mae:.2f}/Quintal vs Baseline MAE: ₹{baseline_mae:.2f}/Quintal.",
        )
