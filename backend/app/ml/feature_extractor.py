"""
Feature engineering module for agricultural commodity price time series.
Strictly prevents lookahead leakage: all features at time t are computed from observations at <= t - 1.
"""

from typing import List, Tuple
import numpy as np
import pandas as pd


FEATURE_COLUMNS = [
    "lag_1",
    "lag_2",
    "lag_3",
    "lag_7",
    "lag_14",
    "rolling_mean_7",
    "rolling_std_7",
    "rolling_mean_14",
    "day_of_week",
    "month",
    "day_of_year",
    "arrival_qty_lag_1",
    "spread_lag_1",
]


def build_time_series_features(
    series_df: pd.DataFrame,
    target_col: str = "modal_price",
    horizon: int = 1,
) -> Tuple[pd.DataFrame, List[str]]:
    """
    Transforms chronological price series for a single (crop, market) into features & targets.

    Parameters:
        series_df: DataFrame containing at least ['observation_date', 'modal_price', 'min_price', 'max_price']
                   sorted in ascending chronological order.
        target_col: column to forecast ('modal_price').
        horizon: number of days forward to predict (1 = next observation, 7 = 7 days ahead).

    Returns:
        (feature_df, feature_names) where every row's features use strictly past data.
    """
    df = series_df.copy()
    df["observation_date"] = pd.to_datetime(df["observation_date"])
    df = df.sort_values("observation_date").reset_index(drop=True)

    # Shifted lags (lag 1 is observation at t - 1 relative to target date)
    # If horizon == 1, target is at t, lag 1 is t-1
    # If horizon == 7, features known at t forecast target at t + 7
    df["lag_1"] = df[target_col].shift(1)
    df["lag_2"] = df[target_col].shift(2)
    df["lag_3"] = df[target_col].shift(3)
    df["lag_7"] = df[target_col].shift(7)
    df["lag_14"] = df[target_col].shift(14)

    # Rolling statistics over strictly past window (shift 1 ensures current value not in rolling calculation)
    shifted_target = df[target_col].shift(1)
    df["rolling_mean_7"] = shifted_target.rolling(window=7, min_periods=3).mean()
    df["rolling_std_7"] = shifted_target.rolling(window=7, min_periods=3).std().fillna(0)
    df["rolling_mean_14"] = shifted_target.rolling(window=14, min_periods=5).mean()

    # Calendar features known at prediction time
    df["day_of_week"] = df["observation_date"].dt.day_of_week
    df["month"] = df["observation_date"].dt.month
    df["day_of_year"] = df["observation_date"].dt.day_of_year

    # Arrival quantity & Price spread at t-1 if available
    if "arrival_qty_tonnes" in df.columns and df["arrival_qty_tonnes"].notna().any():
        median_val = float(df["arrival_qty_tonnes"].median()) if not pd.isna(df["arrival_qty_tonnes"].median()) else 0.0
        df["arrival_qty_lag_1"] = df["arrival_qty_tonnes"].fillna(median_val).shift(1).fillna(median_val)
    else:
        df["arrival_qty_lag_1"] = 0.0

    if "min_price" in df.columns and "max_price" in df.columns:
        df["spread_lag_1"] = (df["max_price"] - df["min_price"]).shift(1).fillna(0)
    else:
        df["spread_lag_1"] = 0.0

    # Target variable (shifted forward by horizon if multi-day direct forecasting)
    if horizon > 1:
        df["target"] = df[target_col].shift(-horizon)
    else:
        df["target"] = df[target_col]

    # Drop warm-up rows where rolling/lag features are NaN
    cleaned_df = df.dropna(subset=FEATURE_COLUMNS + ["target"]).reset_index(drop=True)
    return cleaned_df, FEATURE_COLUMNS
