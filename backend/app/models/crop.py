from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.orm import relationship

from app.database.session import Base


class Crop(Base):
    __tablename__ = "crops"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    hindi_name = Column(String(100), nullable=True)
    category = Column(String(50), nullable=True, index=True)  # e.g., Cereal, Pulse, Vegetable
    standard_unit = Column(String(20), default="Quintal", nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    prices = relationship("PriceRecord", back_populates="crop", cascade="all, delete-orphan")
    forecasts = relationship("PriceForecast", back_populates="crop", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Crop(id={self.id}, name='{self.name}', category='{self.category}')>"
