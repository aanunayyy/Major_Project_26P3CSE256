from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, DateTime

from app.database.session import Base


class ModelMetric(Base):
    __tablename__ = "model_metrics"

    id = Column(Integer, primary_key=True, index=True)
    model_name = Column(String(100), nullable=False)
    model_version = Column(String(50), nullable=False, index=True)
    crop_name = Column(String(100), nullable=False, index=True)
    market_name = Column(String(150), nullable=False, index=True)
    crop_id = Column(Integer, nullable=True, index=True)
    market_id = Column(Integer, nullable=True, index=True)
    horizon_days = Column(Integer, default=7, nullable=False)
    train_samples = Column(Integer, nullable=False)
    test_samples = Column(Integer, nullable=False)
    mae = Column(Float, nullable=False)
    rmse = Column(Float, nullable=False)
    mape = Column(Float, nullable=False)
    baseline_mae = Column(Float, nullable=False)
    baseline_rmse = Column(Float, nullable=False)
    baseline_mape = Column(Float, nullable=False)
    r2_score = Column(Float, nullable=False)
    features_used = Column(String(500), nullable=True)
    trained_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    def __repr__(self) -> str:
        return f"<ModelMetric(model='{self.model_name}', crop='{self.crop_name}', market='{self.market_name}', MAE={self.mae:.2f})>"
