from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, DateTime
from sqlalchemy.orm import relationship

from app.database.session import Base


class Market(Base):
    __tablename__ = "markets"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False, index=True)
    state = Column(String(100), nullable=False, index=True)
    district = Column(String(100), nullable=False, index=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    prices = relationship("PriceRecord", back_populates="market", cascade="all, delete-orphan")
    forecasts = relationship("PriceForecast", back_populates="market", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Market(id={self.id}, name='{self.name}', district='{self.district}', state='{self.state}')>"
