"""Bonus Feature 2: Four-week daily night-order demand forecast with time-based validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from src.database import get_db_path, query_df
from src.download_data import get_processed_dir


def _calc_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    err = y_true - y_pred
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err**2)))
    wape = float(np.sum(np.abs(err)) / np.sum(np.abs(y_true)) * 100.0) if np.sum(np.abs(y_true)) > 0 else 0.0
    return {"MAE": round(mae, 2), "RMSE": round(rmse, 2), "WAPE_pct": round(wape, 2)}


def _fit_and_forecast_series(daily_df: pd.DataFrame, horizon_days: int = 28, val_days: int = 14) -> dict[str, Any]:
    """Compare Seasonal-Naive (7-day), Day-of-Week Mean, and Ridge Trend+DOW on time-based split."""
    df = daily_df.sort_values("order_date").reset_index(drop=True)
    df["t"] = np.arange(len(df), dtype=float)
    df["dow"] = pd.to_datetime(df["order_date"]).dt.day_of_week

    train = df.iloc[:-val_days].copy()
    val = df.iloc[-val_days:].copy()

    y_val = val["night_orders"].to_numpy(dtype=float)

    # Model 1: Seasonal Naive (t - 7)
    snaive_preds = []
    full_y = df["night_orders"].to_numpy(dtype=float)
    val_start = len(train)
    for i in range(val_days):
        idx = val_start + i
        snaive_preds.append(full_y[idx - 7] if idx >= 7 else float(train["night_orders"].mean()))
    snaive_preds = np.array(snaive_preds, dtype=float)

    # Model 2: Day-of-Week Historical Mean (train only)
    dow_means = train.groupby("dow")["night_orders"].mean().to_dict()
    dow_preds = val["dow"].map(dow_means).to_numpy(dtype=float)

    # Model 3: Ridge Regression with Linear Trend + Day-of-Week One-Hot
    X_train = pd.get_dummies(train[["t", "dow"]], columns=["dow"], drop_first=True, dtype=float)
    X_val = pd.get_dummies(val[["t", "dow"]], columns=["dow"], drop_first=True, dtype=float).reindex(
        columns=X_train.columns, fill_value=0.0
    )
    ridge = Ridge(alpha=1.0)
    ridge.fit(X_train, train["night_orders"])
    ridge_preds = np.clip(ridge.predict(X_val), 0.0, None)

    scores = {
        "Seasonal Naive (7-day)": _calc_metrics(y_val, snaive_preds),
        "Day-of-Week Mean": _calc_metrics(y_val, dow_preds),
        "Ridge (Trend + DOW)": _calc_metrics(y_val, ridge_preds),
    }

    best_model = min(scores.keys(), key=lambda m: scores[m]["RMSE"])
    best_rmse = scores[best_model]["RMSE"]

    # Refit best model on full 56 days and forecast next 28 days
    last_date = pd.to_datetime(df["order_date"].max())
    future_dates = pd.date_range(last_date + pd.Timedelta(days=1), periods=horizon_days, freq="D")
    future_df = pd.DataFrame({"order_date": future_dates})
    future_df["t"] = np.arange(len(df), len(df) + horizon_days, dtype=float)
    future_df["dow"] = future_df["order_date"].dt.day_of_week

    if best_model == "Seasonal Naive (7-day)":
        last_7 = df["night_orders"].iloc[-7:].to_numpy(dtype=float)
        future_pred = np.tile(last_7, int(np.ceil(horizon_days / 7)))[:horizon_days]
    elif best_model == "Day-of-Week Mean":
        full_dow = df.groupby("dow")["night_orders"].mean().to_dict()
        future_pred = future_df["dow"].map(full_dow).to_numpy(dtype=float)
    else:
        X_full = pd.get_dummies(df[["t", "dow"]], columns=["dow"], drop_first=True, dtype=float)
        X_fut = pd.get_dummies(future_df[["t", "dow"]], columns=["dow"], drop_first=True, dtype=float).reindex(
            columns=X_full.columns, fill_value=0.0
        )
        ridge_full = Ridge(alpha=1.0)
        ridge_full.fit(X_full, df["night_orders"])
        future_pred = np.clip(ridge_full.predict(X_fut), 0.0, None)

    future_df["forecast"] = np.round(future_pred, 1)
    # 95% prediction interval using validation RMSE (+/- 1.96 * RMSE, widening slightly with horizon)
    horizon_scale = np.sqrt(1.0 + np.arange(horizon_days) / 28.0 * 0.25)
    future_df["ci_lower"] = np.round(np.clip(future_df["forecast"] - 1.96 * best_rmse * horizon_scale, 0.0, None), 1)
    future_df["ci_upper"] = np.round(future_df["forecast"] + 1.96 * best_rmse * horizon_scale, 1)

    return {
        "model_scores": scores,
        "best_model": best_model,
        "actuals": df[["order_date", "night_orders"]].assign(
            order_date=lambda d: d["order_date"].dt.strftime("%Y-%m-%d")
        ).to_dict(orient="records"),
        "forecast": future_df[["order_date", "forecast", "ci_lower", "ci_upper"]].assign(
            order_date=lambda d: d["order_date"].dt.strftime("%Y-%m-%d")
        ).to_dict(orient="records"),
    }


def run_demand_forecast(
    db_path: Path | None = None,
    processed_dir: Path | None = None,
) -> dict[str, Any]:
    """Generate overall and city-level 4-week night demand forecasts."""
    db = db_path or get_db_path()
    proc = processed_dir or get_processed_dir()

    daily_city = query_df(
        """
        SELECT
            order_date,
            city,
            COUNT(*) AS night_orders
        FROM cleaned_orders
        WHERE is_post_launch AND is_night
        GROUP BY 1, 2
        ORDER BY 1, 2
        """,
        db_path=db,
    )
    daily_city["order_date"] = pd.to_datetime(daily_city["order_date"])

    # Overall daily series
    overall_daily = daily_city.groupby("order_date", as_index=False)["night_orders"].sum()
    overall_res = _fit_and_forecast_series(overall_daily, horizon_days=28, val_days=14)

    # Day-of-week seasonality summary
    overall_daily["day_name"] = overall_daily["order_date"].dt.day_name()
    overall_daily["dow"] = overall_daily["order_date"].dt.day_of_week
    dow_summary = (
        overall_daily.groupby(["dow", "day_name"], as_index=False)["night_orders"]
        .mean()
        .sort_values("dow")
        .assign(night_orders=lambda d: d["night_orders"].round(1))
        .to_dict(orient="records")
    )

    # City-level forecasts
    city_forecasts = {}
    for city in sorted(daily_city["city"].unique()):
        cdf = daily_city.loc[daily_city["city"] == city, ["order_date", "night_orders"]].copy()
        city_forecasts[city] = _fit_and_forecast_series(cdf, horizon_days=28, val_days=14)

    result = {
        "overall": overall_res,
        "dow_seasonality": dow_summary,
        "cities": city_forecasts,
        "limitations": (
            "Only 8 post-launch weeks (56 daily observations) are available since the 28 Sep 2026 launch. "
            "Monthly seasonality, holiday effects, and long-term trend changes cannot be reliably estimated from 8 weeks."
        ),
    }
    with open(proc / "demand_forecast.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    return result


if __name__ == "__main__":
    res = run_demand_forecast()
    print("Best overall model:", res["overall"]["best_model"])
    print("Model scores:", json.dumps(res["overall"]["model_scores"], indent=2))
