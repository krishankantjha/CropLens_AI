"""
Fixed-Ridge absolute residual stream, the three detectors, and the follow-up actions.

The three detector lines stay on the 2019–2023 Ridge. For the crop and mandi
being checked, a separate walk can teach that price guess again after a shift
and can hold the guess back when recent gaps are large.
"""

from __future__ import annotations

import threading
from datetime import date, datetime
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from backend.app.services.canonical_features import MODEL_FEATURE_COLUMNS
from backend.app.services.residual_change_detection import (
    ADWIN_DELTA,
    CALIBRATION_END,
    CALIBRATION_START,
    PAGE_HINKLEY_DELTA,
    PAGE_HINKLEY_LAMBDA,
    REESTIMATION_OBSERVATIONS,
    ROLLING_THRESHOLD_C,
    reference_stats,
    run_adwin,
    run_page_hinkley,
    run_rolling_threshold,
)

TARGET_COLUMN = "target_next_day_modal_price"
MIN_CALIBRATION_OBSERVATIONS = 30
MODEL_NAME = "Fixed Ridge (2019-2023, alpha=1.0)"
PARAMETERS_NOTE = (
    "Page–Hinkley delta=0.5 and lambda=50, ADWIN delta=0.05, "
    "rolling coefficient c=3. These are protocol defaults. "
    "They were not selected by 2024 delay minimization and were not tuned on 2025."
)
DISCLAIMER = (
    "A change means recent price guesses landed differently from early 2024. "
    "It is not a weather or supply warning. If any check changes, and at least 30 days have passed, "
    "the price guess for this crop and mandi is taught again on the latest 365 days of prices. "
    "If recent gaps stay large, that price guess is held back."
)

_CACHE_LOCK = threading.Lock()
_CACHE: dict[tuple, dict[tuple[str, str], dict]] = {}


def clear_residual_monitor_cache() -> None:
    with _CACHE_LOCK:
        _CACHE.clear()


def attach_next_day_target(frame: pd.DataFrame) -> pd.DataFrame:
    """Same next-calendar-day target rule as the canonical trainer."""
    working = frame.sort_values(["market", "commodity", "date"]).copy()
    working["date"] = pd.to_datetime(working["date"], errors="coerce")
    if working["date"].isna().any():
        raise ValueError("Residual monitor dataset contains invalid dates.")
    if working.duplicated(["market", "commodity", "date"]).any():
        raise ValueError("Residual monitor dataset contains duplicate market-commodity-date rows.")
    grouped = working.groupby(["market", "commodity"], sort=False)
    next_date = grouped["date"].shift(-1)
    next_price = grouped["modal_price"].shift(-1)
    valid_next_day = next_date.eq(working["date"] + pd.Timedelta(days=1))
    working[TARGET_COLUMN] = next_price.where(valid_next_day)
    labeled = working[working[TARGET_COLUMN].notna()].copy()
    if labeled.empty:
        raise ValueError("No next-calendar-day price labels are available.")
    return labeled


def split_fixed_ridge_frames(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Train on feature dates through 2023. Every later labeled row is scored only."""
    labeled = attach_next_day_target(frame)
    missing = [column for column in MODEL_FEATURE_COLUMNS if column not in labeled.columns]
    if missing:
        raise ValueError("Feature contract columns unavailable: " + ", ".join(missing))
    train = labeled.loc[labeled["date"].dt.year <= 2023].copy()
    later = labeled.loc[labeled["date"] > pd.Timestamp("2023-12-31")].copy()
    if train.empty:
        raise ValueError("The 2019–2023 Ridge fit has no labeled training rows.")
    if later.empty:
        raise ValueError("No labeled rows exist after the 2019–2023 Ridge fit.")
    if train["date"].max() > pd.Timestamp("2023-12-31"):
        raise ValueError("Ridge training frame includes a date after 2023.")
    if later["date"].min() < pd.Timestamp("2024-01-01"):
        raise ValueError("Scored frame includes a date inside the Ridge training period.")
    return train, later


def _fit_fixed_ridge(train: pd.DataFrame) -> Pipeline:
    pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("ridge", Ridge(alpha=1.0, random_state=42)),
    ])
    features = train.loc[:, list(MODEL_FEATURE_COLUMNS)]
    if np.isinf(features.to_numpy(dtype=float)).any():
        raise ValueError("Ridge training features contain infinite values.")
    pipeline.fit(features, train[TARGET_COLUMN].to_numpy(dtype=float))
    return pipeline


def fixed_ridge_absolute_residuals(frame: pd.DataFrame) -> pd.DataFrame:
    """Out-of-sample absolute residuals of the frozen 2019–2023 Ridge model."""
    train, later = split_fixed_ridge_frames(frame)
    pipeline = _fit_fixed_ridge(train)
    features = later.loc[:, list(MODEL_FEATURE_COLUMNS)]
    if np.isinf(features.to_numpy(dtype=float)).any():
        raise ValueError("Scored features contain infinite values.")
    predictions = pipeline.predict(features)
    scored = later.loc[:, ["date", "commodity", "market"]].copy()
    actual = later[TARGET_COLUMN].to_numpy(dtype=float)
    scored["abs_error"] = np.abs(actual - predictions)
    scored = scored[np.isfinite(scored["abs_error"])].copy()
    if scored.empty:
        raise ValueError("The fixed Ridge model produced no finite residuals.")
    return scored.reset_index(drop=True)


def _round_optional(value: Optional[float]) -> Optional[float]:
    if value is None or not np.isfinite(value):
        return None
    return round(float(value), 4)


def _iso(value: date | datetime | pd.Timestamp) -> str:
    if isinstance(value, pd.Timestamp):
        return value.date().isoformat()
    if isinstance(value, datetime):
        return value.date().isoformat()
    return value.isoformat()


def _detector_payload(result, dates: list[pd.Timestamp]) -> dict:
    last_alarm = None
    if result.alarm_positions:
        last_alarm = _iso(dates[result.alarm_positions[-1]])
    return {
        "detector": result.detector,
        "status": result.status,
        "alarm_active": result.alarm_active,
        "last_alarm_date": last_alarm,
        "alarm_count": len(result.alarm_positions),
        "active_reference_mean": _round_optional(result.reference_mean),
        "active_reference_std": _round_optional(result.reference_std),
        "latest_abs_error": _round_optional(result.latest_value),
        "monitored_observations": result.monitored_observations,
    }


def monitor_series(group: pd.DataFrame, *, mean: Optional[float] = None, std: Optional[float] = None) -> dict:
    """Run all three detectors on one commodity-mandi residual series."""
    ordered = group.sort_values("date")
    calibration_start = pd.Timestamp(CALIBRATION_START)
    calibration_end = pd.Timestamp(CALIBRATION_END)
    calibration = ordered[(ordered["date"] >= calibration_start) & (ordered["date"] <= calibration_end)]
    monitored = ordered[ordered["date"] > calibration_end]
    calibration_values = [float(value) for value in calibration["abs_error"].tolist()]
    monitored_values = [float(value) for value in monitored["abs_error"].tolist()]
    monitored_dates = list(monitored["date"])
    base = {
        "commodity": str(ordered["commodity"].iloc[-1]),
        "market": str(ordered["market"].iloc[-1]),
        "model": MODEL_NAME,
        "monitored_stream": "absolute residual of next-day modal price",
        "calibration_start": CALIBRATION_START.isoformat(),
        "calibration_end": CALIBRATION_END.isoformat(),
        "calibration_observations": int(len(calibration_values)),
        "calibration_mean_abs_error": None,
        "calibration_std_abs_error": None,
        "parameters_note": PARAMETERS_NOTE,
        "disclaimer": DISCLAIMER,
        "parameters": {
            "page_hinkley_delta": PAGE_HINKLEY_DELTA,
            "page_hinkley_lambda": PAGE_HINKLEY_LAMBDA,
            "adwin_delta": ADWIN_DELTA,
            "rolling_threshold_c": ROLLING_THRESHOLD_C,
            "reestimation_observations": float(REESTIMATION_OBSERVATIONS),
            "tuned_on_2024": False,
            "tuned_on_2025": False,
        },
    }
    if len(calibration_values) < MIN_CALIBRATION_OBSERVATIONS or mean is None and len(calibration_values) < 2:
        empty = {
            "status": "insufficient_history",
            "alarm_active": False,
            "last_alarm_date": None,
            "alarm_count": 0,
            "active_reference_mean": None,
            "active_reference_std": None,
            "latest_abs_error": _round_optional(monitored_values[-1] if monitored_values else None),
            "monitored_observations": len(monitored_values),
        }
        base["detectors"] = [
            {"detector": name, **empty}
            for name in ("page_hinkley", "adwin", "rolling_threshold")
        ]
        return base
    if mean is None or std is None:
        mean, std = reference_stats(calibration_values)
    base["calibration_mean_abs_error"] = _round_optional(mean)
    base["calibration_std_abs_error"] = _round_optional(std)
    if not monitored_values:
        waiting = {
            "status": "not_yet_monitored",
            "alarm_active": False,
            "last_alarm_date": None,
            "alarm_count": 0,
            "active_reference_mean": _round_optional(mean),
            "active_reference_std": _round_optional(std),
            "latest_abs_error": None,
            "monitored_observations": 0,
        }
        base["detectors"] = [
            {"detector": name, **waiting}
            for name in ("page_hinkley", "adwin", "rolling_threshold")
        ]
        return base
    detectors = [
        run_page_hinkley(monitored_values, mean, std),
        run_adwin(monitored_values, mean, std),
        run_rolling_threshold(monitored_values, mean, std),
    ]
    base["detectors"] = [_detector_payload(result, monitored_dates) for result in detectors]
    return base


def _cache_key(frame: pd.DataFrame) -> tuple:
    dates = pd.to_datetime(frame["date"], errors="coerce")
    maximum = dates.max()
    maximum_key = None if pd.isna(maximum) else str(maximum)
    return (id(frame), len(frame), maximum_key)


def monitor_panel(frame: pd.DataFrame) -> dict[tuple[str, str], dict]:
    """Fit the frozen Ridge once and monitor every commodity-mandi series."""
    key = _cache_key(frame)
    with _CACHE_LOCK:
        cached = _CACHE.get(key)
    if cached is not None:
        return cached
    residuals = fixed_ridge_absolute_residuals(frame)
    reports: dict[tuple[str, str], dict] = {}
    for (commodity, market), group in residuals.groupby(["commodity", "market"], sort=False):
        report = monitor_series(group)
        reports[(str(commodity).casefold(), str(market).casefold())] = report
    with _CACHE_LOCK:
        _CACHE.clear()
        _CACHE[key] = reports
    return reports


def monitor_market(frame: pd.DataFrame, commodity: str, market: str) -> Optional[dict]:
    reports = monitor_panel(frame)
    key = (commodity.casefold(), market.casefold())
    report = reports.get(key)
    if report is None:
        return None
    if "adaptation" not in report:
        with _CACHE_LOCK:
            if "adaptation" not in report:
                from backend.app.services.residual_adaptation import attach_adapt_and_gate
                attach_adapt_and_gate(frame, report, commodity, market)
    return report
