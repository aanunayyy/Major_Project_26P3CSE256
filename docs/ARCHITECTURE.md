# Smart Agri Market Intelligence Platform — System Architecture

## 1. Executive Architecture Overview

The **Smart Agri Market Intelligence Platform** is an enterprise-grade agricultural market intelligence platform designed for Indian smallholder farmers.

```
┌─────────────────────────────────────────────────────────────┐
│                       Client Browser                        │
│          React 18 + Vite + Tailwind CSS + Recharts          │
│   (Bilingual Context, Voice Placeholder, Dynamic Forecasts) │
└──────────────────────────────┬──────────────────────────────┘
                               │ REST HTTP / JSON
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                 FastAPI Application Server                  │
│  Routers: /health, /crops, /markets, /prices, /forecasts,   │
│                 /models, /insights, /admin                  │
│    Validation: Pydantic v2 | Lifespan DB Safe Migration     │
└──────────────┬──────────────────────────────┬───────────────┘
               │                              │
               ▼                              ▼
┌──────────────────────────────┐ ┌────────────────────────────┐
│      SQLAlchemy 2.0 ORM      │ │     Machine Learning Core  │
│  (SQLite Dev -> Postgres)    │ │ - Chronological Features   │
│ - crops                      │ │ - Walk-Forward Validation  │
│ - markets                    │ │ - Naive Baselines Benchmarks│
│ - price_records              │ │ - HistGradientBoosting     │
│ - price_forecasts            │ │ - Multi-step Uncertainty   │
│ - model_metrics              │ │ - Persisted *.joblib models│
└──────────────────────────────┘ └────────────────────────────┘
```

## 2. Relational Database Schema (Phase 2)

### `crops`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | Integer | Primary Key | Auto-increment identifier |
| `name` | String(100) | Unique, Indexed | Standard English commodity name |
| `hindi_name` | String(100) | Nullable | Hindi representation (e.g. गेहूं, सरसों) |
| `category` | String(50) | Indexed | Cereal, Pulse, Vegetable, Fruit, Oilseed |
| `standard_unit` | String(20) | Default: 'Quintal' | Price calculation unit |
| `created_at` | DateTime | Non-null | Registration timestamp |

### `markets` (APMC Mandis)
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | Integer | Primary Key | Unique mandi identifier |
| `name` | String(150) | Indexed | Official mandi name (e.g. Azadpur Mandi) |
| `state` | String(100) | Indexed | State (e.g. Delhi, Punjab, Uttar Pradesh) |
| `district` | String(100) | Indexed | District |
| `latitude` | Float | Nullable | Mandi GPS latitude |
| `longitude` | Float | Nullable | Mandi GPS longitude |
| `created_at` | DateTime | Non-null | Mandi record timestamp |

### `price_records` (Observed Mandi Transactions)
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | Integer | Primary Key | Record identifier |
| `crop_id` | Integer | FK(crops.id), Indexed | Linked crop |
| `market_id` | Integer | FK(markets.id), Indexed | Linked market |
| `observation_date` | Date | Indexed | Date of price observation |
| `min_price` | Float | Non-null | Minimum arrival price (₹/Quintal) |
| `max_price` | Float | Non-null | Maximum arrival price (₹/Quintal) |
| `modal_price` | Float | Non-null | Most frequent transaction price (₹/Quintal) |
| `variety` | String(100) | Nullable | Crop variety (e.g. Standard, FAQ) |
| `grade` | String(50) | Nullable | Quality grade |
| `arrival_qty_tonnes` | Float | Nullable | Volume of mandi arrivals in metric tonnes |
| `price_unit` | String(30) | Default: 'INR/Quintal'| Price denomination |
| `source` | String(100) | Nullable | Origin (e.g. Agmarknet) |
| `created_at` | DateTime | Non-null | Ingestion timestamp |

*Unique Constraint*: `UniqueConstraint(crop_id, market_id, observation_date, variety)` ensuring strict idempotency upon repeated data imports.

### `price_forecasts` (ML Predictions)
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | Integer | Primary Key | Forecast record identifier |
| `crop_id` | Integer | FK(crops.id), Indexed | Target crop |
| `market_id` | Integer | FK(markets.id), Indexed | Target mandi |
| `forecast_date` | Date | Indexed | Future date being predicted |
| `predicted_modal_price` | Float | Non-null | Estimated modal price |
| `confidence_lower` | Float | Nullable | 95% confidence lower bound |
| `confidence_upper` | Float | Nullable | 95% confidence upper bound |
| `model_version` | String(50) | Non-null | Model tag (e.g. 'v1.0-hist_gradient_boosting') |
| `model_name` | String(100) | Non-null | Algorithm name |
| `generated_at` | DateTime | Non-null | Generation timestamp |

### `model_metrics` (ML Evaluation Tracking)
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | Integer | Primary Key | Metric entry ID |
| `model_name` | String(100) | Non-null | Algorithm name |
| `model_version` | String(50) | Indexed | Version identifier |
| `crop_name` | String(100) | Indexed | Target commodity |
| `market_name` | String(150) | Indexed | Target mandi |
| `horizon_days` | Integer | Non-null | Target forecast horizon |
| `train_samples` | Integer | Non-null | Number of training rows |
| `test_samples` | Integer | Non-null | Number of holdout test rows |
| `mae` | Float | Non-null | Test Mean Absolute Error (₹/Q) |
| `rmse` | Float | Non-null | Test Root Mean Squared Error (₹/Q) |
| `mape` | Float | Non-null | Mean Absolute Percentage Error (%) |
| `baseline_mae` | Float | Non-null | Naive Baseline MAE (₹/Q) |
| `baseline_rmse`| Float | Non-null | Naive Baseline RMSE (₹/Q) |
| `r2_score` | Float | Non-null | Coefficient of determination |
| `features_used`| String(500) | Nullable | List of feature names |
| `trained_at` | DateTime | Non-null | Training timestamp |

---

## 3. API Specification

| Endpoint | Method | Description |
|---|---|---|
| `/api/health` | GET | Service status, database type, and version |
| `/api/crops` | GET | List of all monitored agricultural commodities |
| `/api/markets` | GET | List of all registered APMC mandis (optional `state` filter) |
| `/api/prices` | GET | Filtered raw mandi price observations |
| `/api/prices/trends` | GET | Aggregated daily price time series with min, max, avg |
| `/api/forecasts` | GET | Multi-day forward forecasts with confidence intervals |
| `/api/models/metrics` | GET | Registry of evaluated models and holdout metrics |
| `/api/insights/summary` | GET | Real database statistics and high/low extremes |
| `/api/markets/compare` | GET | Inter-mandi comparison, net returns, and 0–100 opportunity score |
| `/api/markets/net-return` | POST | Itemized net return breakdown for single market |
| `/api/markets/opportunities` | GET | Ranked market opportunity items for a crop |
| `/api/markets/risk` | GET | Price volatility (CV %), momentum, and model uncertainty |
| `/api/insights/anomalies` | GET | 21-day rolling MAD price anomaly detection (Modified Z-score) |
| `/api/admin/data/import` | POST | Trigger data ingestion from CSV |
| `/api/admin/models/train` | POST | Trigger ML model training for crop/mandi |

---

## 4. Phase 3 Decision Support & Logistics Return Engine

### 4.1 Transportation Cost Estimation Formula
Estimated road freight incorporates geodesic distance between mandi GPS coordinates with an Indian highway winding factor:
$$\text{Estimated Road Distance (km)} = \text{Haversine Distance}(\text{lat}_1, \text{lon}_1, \text{lat}_2, \text{lon}_2) \times 1.25$$

Total vehicle freight charges:
$$\text{Transport Cost (₹)} = \text{Distance (km)} \times \text{Cost per km (₹)} + \text{Fixed Charges}$$
$$\text{Freight per Quintal} = \frac{\text{Transport Cost}}{\text{Quantity (Quintals)}}$$

*Note*: Farmers can manually override the road distance if their actual route distance is known.

### 4.2 Expected Net Returns Calculation
For a given crop, mandi, and produce quantity:
$$\text{Gross Commodity Value} = \text{Quantity} \times \text{Modal Price}$$
$$\text{APMC Mandi Cess} = \text{Gross Value} \times 1.5\%$$
$$\text{Bag Handling / Loading} = \text{Quantity} \times ₹15.00/\text{Quintal}$$
$$\text{Estimated Net Return} = \text{Gross Value} - \text{Transport Cost} - \text{APMC Cess} - \text{Bag Handling}$$
$$\text{Net Return per Quintal} = \frac{\text{Estimated Net Return}}{\text{Quantity}}$$

### 4.3 Market Opportunity Score (0–100)
Every candidate mandi receives an explainable 0–100 score based on transparent components:
1. **Net Return Realization (60 Points Max)**:
   $$\text{Score}_{\text{net}} = 60 \times \frac{\text{Net Return}_{\text{mandi}} - \text{Min Net Return}}{\max(1, \text{Max Net Return} - \text{Min Net Return})}$$
2. **Price Stability & Risk (20 Points Max)**:
   - $CV < 2.5\%$: 20 points (High Stability / Lower Risk)
   - $2.5\% \le CV \le 6.0\%$: 14 points (Moderate Risk)
   - $CV > 6.0\%$: 8 points (Higher Volatility)
   - Sparse baseline ($<10$ records): 10 points (Neutral)
3. **Data Freshness & Forecast Availability (20 Points Max)**:
   - Persisted ML Forecast Available: 12 points (otherwise 4 points)
   - Observation Freshness: $\le 3$ days (8 pts), $\le 14$ days (5 pts), older (2 pts)

### 4.4 Price Anomaly Detection (Rolling MAD)
Statistical price irregularities are evaluated using a rolling 21-observation Median Absolute Deviation (MAD):
$$\text{MAD} = \text{Median}(|P_i - \tilde{P}|)$$
$$\text{Modified Z-Score} = \frac{0.6745 \times (P_t - \tilde{P})}{\text{MAD}}$$
- Threshold: $|Z| \ge 2.5$ flags an anomaly.
- $Z \ge 3.5$ flags a severe spike/dip.
- All deviations clearly disclaim that statistical divergence reflects mathematical variation without claiming unverified external causal factors.
