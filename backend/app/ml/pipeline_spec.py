"""
ML Pipeline Interfaces and Type Definitions for Phase 2.

This module outlines the clean contract between the ML lifecycle stages:
1. Ingestion & Preprocessing: Ingests raw mandi price series from CSV/API.
2. Feature Engineering: Lags (t-1, t-7, t-30), rolling moving averages, seasonal day-of-year, rainfall/arrival volume.
3. Model Training & Evaluation: Time-series cross validation (Walk-forward), MAE/RMSE tracking.
4. Model Persistence: Serializing fitted pipelines to `models/*.joblib`.
5. Inference Engine: Generating multi-day modal price forecasts.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from datetime import date
from pydantic import BaseModel


class FeatureSet(BaseModel):
    crop_id: int
    market_id: int
    feature_matrix: List[Dict[str, Any]]
    target_vector: Optional[List[float]] = None


class ModelEvaluationMetrics(BaseModel):
    mae: float
    rmse: float
    mape: float
    r2_score: float
    evaluation_date: date
    sample_size: int


class BaseDataIngestion(ABC):
    @abstractmethod
    def load_raw_data(self, source_path: str) -> Any:
        """Loads raw historical mandi price datasets."""
        pass

    @abstractmethod
    def clean_and_normalize(self, raw_df: Any) -> Any:
        """Cleans missing records, harmonizes variety names, and standardizes units."""
        pass


class BaseFeatureEngineering(ABC):
    @abstractmethod
    def extract_features(self, df: Any) -> FeatureSet:
        """Calculates temporal lags, rolling averages, seasonality indices."""
        pass


class BaseModelTrainer(ABC):
    @abstractmethod
    def train(self, features: FeatureSet) -> Any:
        """Trains regressor (e.g. Random Forest / LightGBM) on temporal splits."""
        pass

    @abstractmethod
    def evaluate(self, model: Any, test_features: FeatureSet) -> ModelEvaluationMetrics:
        """Evaluates prediction error against actual historical observations."""
        pass


class BaseInferenceService(ABC):
    @abstractmethod
    def predict_future_prices(
        self, crop_id: int, market_id: int, horizon_days: int = 15
    ) -> List[Dict[str, Any]]:
        """Produces predicted modal prices with confidence bounds."""
        pass
