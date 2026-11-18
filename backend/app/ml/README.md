# Machine Learning Subsystem Architecture

## Overview
The Smart Agri Market Intelligence Platform machine learning subsystem is designed for forecasting agricultural commodity prices across Indian mandis.

In accordance with Phase 1 principles:
- **No mock/synthetic models** or fabricated accuracy metrics are present.
- Architectural boundaries and data flow contracts are established.
- Concrete model training, backtesting, and serialization will occur in Phase 2 once the primary historical mandi dataset (e.g. Agmarknet / data.gov.in) is integrated.

## Pipeline Lifecycle

```
[Raw Mandi Records] (data/raw/)
        │
        ▼ (Stage 1: Ingestion & Cleaning)
[Processed Tabular Data] (data/processed/)
        │
        ▼ (Stage 2: Feature Engineering - Lags, Moving Avgs, Seasonality)
[Feature Store / Matrices]
        │
        ▼ (Stage 3: Training & Walk-Forward Cross Validation)
[Model Evaluation] -> MAE, RMSE, MAPE Metrics
        │
        ▼ (Stage 4: Serialization)
[Saved Models] (models/*.joblib)
        │
        ▼ (Stage 5: Forecast Delivery Service)
[FastAPI Endpoints & Database `price_forecasts` table]
```

## Planned Features for Phase 2
1. **Lags**: 1-day, 7-day, 14-day, 30-day historical modal prices.
2. **Rolling Moving Averages**: 7-day, 15-day, and 30-day rolling mean & standard deviation.
3. **Temporal & Seasonal**: Month of year, day of week, harvest season indicator (Kharif / Rabi / Zaid).
4. **Market Distance / Regional Dynamics**: Inter-market spatial price spreads.
