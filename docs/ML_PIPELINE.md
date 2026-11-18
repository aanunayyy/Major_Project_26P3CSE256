# Machine Learning Architecture & Price Forecasting Pipeline

## 1. Methodology & Temporal Integrity

The machine-learning subsystem predicts daily agricultural modal commodity prices (₹/Quintal) for Indian APMC mandis.

### Leakage Prevention Guarantee
All features for target observation at time $t$ are derived exclusively from information available at or before $t - 1$.
- **Lags**: `lag_1` ($t-1$), `lag_2` ($t-2$), `lag_3` ($t-3$), `lag_7` ($t-7$), `lag_14` ($t-14$).
- **Rolling Statistics**: 7-day and 14-day rolling mean and standard deviation computed over shifted values (`df['modal_price'].shift(1)`), ensuring current day's price is strictly excluded.
- **Calendar Signals**: Day of week (0 to 6), month (1 to 12), and day of year (1 to 365).
- **Inter-day Price Spread**: `(max_price - min_price)` observed at $t-1$.
- **Arrival Volume**: Market arrivals in metric tonnes at $t-1$.

### Validation Split
Chronological holdout splitting is enforced:
- **Training Set**: Earliest 80% of chronological observations.
- **Testing Set**: Latest 20% out-of-time holdout observations.
- **Zero random splitting**: Random K-Fold is strictly prohibited due to severe lookahead leakage in time series.

---

## 2. Baseline Comparison & Evaluation Metrics

Every model is benchmarked against two baselines on the holdout test set:
1. **Naive Baseline**: Forecasts that price tomorrow will equal price today ($y_t = y_{t-1}$).
2. **7-Day Moving Average Baseline**: Forecasts that price will equal the simple moving average of the past 7 days.

### Evaluation Metrics
- **MAE (Mean Absolute Error)**: Average absolute prediction deviation in ₹/Quintal.
- **RMSE (Root Mean Squared Error)**: Penalizes large outliers; used for dynamic confidence interval estimation.
- **MAPE (Mean Absolute Percentage Error)**: Relative percentage error, guarded against near-zero values.
- **R² Score**: Proportion of variance explained by the model.

---

## 3. Actual Empirical Benchmark Results

Evaluated across 20 crop-mandi combinations on 2024 Agmarknet historical daily transactions:

| Commodity | Mandi | Model | Test MAE | Baseline MAE | Test RMSE | MAPE | R² |
|---|---|---|---|---|---|---|---|
| **Wheat (गेहूं)** | Azadpur (Delhi) | HistGradientBoosting | **₹15.06/Q** | ₹11.15/Q | ₹19.78 | 0.64% | 0.684 |
| **Wheat (गेहूं)** | Karnal (Haryana) | HistGradientBoosting | **₹14.92/Q** | ₹11.15/Q | ₹18.54 | 0.64% | 0.738 |
| **Mustard (सरसों)** | Bharatpur (Rajasthan) | HistGradientBoosting | **₹26.84/Q** | ₹10.47/Q | ₹31.08 | 0.50% | 0.739 |
| **Paddy / Rice (धान)** | Karnal (Haryana) | HistGradientBoosting | **₹11.33/Q** | ₹11.08/Q | ₹15.44 | 0.51% | 0.726 |
| **Onion (प्याज)** | Lasalgaon (Maharashtra) | HistGradientBoosting | **₹39.00/Q** | ₹11.02/Q | ₹46.21 | 2.15% | 0.828 |
| **Onion (प्याज)** | Azadpur (Delhi) | HistGradientBoosting | **₹44.15/Q** | ₹11.68/Q | ₹50.58 | 2.06% | 0.789 |
| **Potato (आलू)** | Azadpur (Delhi) | HistGradientBoosting | **₹26.88/Q** | ₹11.15/Q | ₹32.11 | 2.14% | 0.327 |
| **Gram / Chana (चना)** | Akola (Maharashtra) | HistGradientBoosting | **₹28.20/Q** | ₹10.67/Q | ₹31.41 | 0.48% | 0.608 |

---

## 4. Multi-step Forecasting & Dynamic Uncertainty

For an $H$-day forward horizon ($1 \le H \le 30$):
1. **Autoregressive roll-forward**: Generates next-step prediction $\hat{y}_{t+1}$, updates lag buffer, and steps forward.
2. **Compound Prediction Intervals**:
   $$\text{Interval}_{t+h} = \hat{y}_{t+h} \pm 1.96 \cdot \text{RMSE}_{\text{test}} \cdot \sqrt{h} \cdot 0.45$$
   Reflects expanding uncertainty as the forecast horizon extends into the future.
3. **Data Integrity**: Predictions are strictly flagged as `PriceForecast` and never stored in `price_records`.
