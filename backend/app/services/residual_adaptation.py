"""Teach the price guess again after a shift, and hold a weak guess back.

Window length 365 days and gate ratios 1.25 / 1.5 were chosen on 2024 only.
They are not retuned when a farmer checks a mandi.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from backend.app.services.canonical_features import MODEL_FEATURE_COLUMNS
from backend.app.services.residual_change_detection import (
    ADWIN_CUT_STRIDE,
    ADWIN_DELTA,
    ADWIN_MAX_WINDOW,
    CALIBRATION_END,
    PAGE_HINKLEY_DELTA,
    PAGE_HINKLEY_LAMBDA,
    REESTIMATION_OBSERVATIONS,
    ROLLING_THRESHOLD_C,
    ROLLING_WINDOW,
    _adwin_alarm,
    _clip_to_unit_interval,
    _standardized,
    reference_stats,
)
from backend.app.services.ridge_residual_monitor import (
    TARGET_COLUMN,
    _fit_fixed_ridge,
    _round_optional,
    split_fixed_ridge_frames,
)

ADAPT_WINDOW_DAYS = 365
ADAPT_COOLDOWN_DAYS = 30
GATE_CAUTION_RATIO = 1.25
GATE_WITHHOLD_RATIO = 1.5
FEATURES = list(MODEL_FEATURE_COLUMNS)


class _Detector:
    def __init__(self, kind: str, mean: float, std: float):
        self.kind = kind
        self.mean = float(mean)
        self.std = float(std)
        self.phase = "monitor"
        self.buffer: list[float] = []
        self.g = 0.0
        self.window: list[float] = []
        self.since_check = 0
        self.roll: list[float] = []

    def update(self, value: float) -> bool:
        observed = float(value)
        if self.phase == "reestimate":
            self.buffer.append(observed)
            if len(self.buffer) >= REESTIMATION_OBSERVATIONS:
                self.mean, self.std = reference_stats(self.buffer)
                self.buffer = []
                self.g = 0.0
                self.window = []
                self.roll = []
                self.since_check = 0
                self.phase = "monitor"
            return False
        if self.kind == "page_hinkley":
            self.g = max(0.0, self.g + _standardized(observed, self.mean, self.std) - PAGE_HINKLEY_DELTA)
            fired = self.g > PAGE_HINKLEY_LAMBDA
        elif self.kind == "rolling_threshold":
            self.roll.append(observed)
            if len(self.roll) > ROLLING_WINDOW:
                self.roll.pop(0)
            if len(self.roll) < ROLLING_WINDOW:
                return False
            limit = self.mean + ROLLING_THRESHOLD_C * self.std / np.sqrt(ROLLING_WINDOW)
            fired = (sum(self.roll) / ROLLING_WINDOW) > limit
        else:
            self.window.append(_clip_to_unit_interval(observed, self.mean))
            if len(self.window) > ADWIN_MAX_WINDOW:
                self.window = self.window[-ADWIN_MAX_WINDOW:]
            self.since_check += 1
            if self.since_check < ADWIN_CUT_STRIDE:
                return False
            self.since_check = 0
            fired = _adwin_alarm(self.window, ADWIN_DELTA)
        if fired:
            self.phase = "reestimate"
            self.buffer = []
            self.g = 0.0
            self.window = []
            self.roll = []
            self.since_check = 0
        return fired


def gate_decision(error_ratio: float, recent_alarms: int) -> str:
    """Normal, caution, or abstain from errors already observed. Future gaps are not an input."""
    if error_ratio >= GATE_WITHHOLD_RATIO or (recent_alarms >= 2 and error_ratio >= GATE_CAUTION_RATIO):
        return "abstain"
    if error_ratio >= GATE_CAUTION_RATIO or recent_alarms >= 1:
        return "caution"
    return "normal"


def refit_allowed(alarmed: bool, days_since_refit: int) -> bool:
    """A second update inside the 30-day cooldown is refused."""
    return bool(alarmed) and days_since_refit >= ADAPT_COOLDOWN_DAYS


def training_window(ordered: pd.DataFrame, position: int, window: int = ADAPT_WINDOW_DAYS) -> pd.DataFrame:
    """Labeled rows already known at this row, newest first-count capped at `window`."""
    if position < 0 or position >= len(ordered):
        raise IndexError("Training window position is outside the series.")
    return ordered.iloc[: position + 1].tail(window)


def _series_frame(frame: pd.DataFrame, commodity: str, market: str) -> pd.DataFrame:
    labeled = frame
    if TARGET_COLUMN not in labeled.columns:
        from backend.app.services.ridge_residual_monitor import attach_next_day_target
        labeled = attach_next_day_target(frame)
    commodity_key = labeled["commodity"].astype(str).str.casefold()
    market_key = labeled["market"].astype(str).str.casefold()
    chosen = labeled[(commodity_key == commodity.casefold()) & (market_key == market.casefold())]
    return chosen.sort_values("date").reset_index(drop=True)


def attach_adapt_and_gate(frame: pd.DataFrame, report: dict, commodity: str, market: str) -> None:
    """Add the update decision and the hold-back decision for one crop and mandi."""
    ordered = _series_frame(frame, commodity, market)
    if ordered.empty or TARGET_COLUMN not in ordered.columns:
        report["adaptation"] = _empty_adaptation()
        report["gate"] = _empty_gate()
        return
    train, _later = split_fixed_ridge_frames(frame)
    model = _fit_fixed_ridge(train)
    scored_index = np.flatnonzero(ordered["date"].to_numpy() > np.datetime64("2023-12-31"))
    if len(scored_index) == 0:
        report["adaptation"] = _empty_adaptation()
        report["gate"] = _empty_gate()
        return

    prediction = model.predict(ordered.iloc[scored_index].loc[:, FEATURES]).astype(float)
    actual = ordered.iloc[scored_index][TARGET_COLUMN].to_numpy(dtype=float)
    dates = pd.to_datetime(ordered.iloc[scored_index]["date"])
    calibration: list[float] = []
    detectors: list[_Detector] = []
    monitoring = False
    since_refit = 0
    refit_dates: list[pd.Timestamp] = []
    alarm_dates: list[pd.Timestamp] = []
    absolute = np.zeros(len(scored_index), dtype=float)
    cutoff = pd.Timestamp(CALIBRATION_END)
    filled = 0

    for index, position in enumerate(scored_index):
        day = pd.Timestamp(dates.iloc[index])
        gap = abs(float(actual[index] - prediction[index]))
        absolute[index] = gap
        filled = index + 1
        if day <= cutoff:
            calibration.append(gap)
        else:
            if not monitoring:
                if len(calibration) < 2:
                    break
                mean, std = reference_stats(calibration)
                detectors = [
                    _Detector("page_hinkley", mean, std),
                    _Detector("adwin", mean, std),
                    _Detector("rolling_threshold", mean, std),
                ]
                monitoring = True
            fired = False
            for detector in detectors:
                fired = detector.update(gap) or fired
            if refit_allowed(fired, since_refit):
                alarm_dates.append(day)
                history = training_window(ordered, int(position), ADAPT_WINDOW_DAYS)
                if len(history) >= 30 and history["date"].max() <= day:
                    model = _fit_fixed_ridge(history)
                    refit_dates.append(day)
                    since_refit = 0
                    if index + 1 < len(scored_index):
                        prediction[index + 1:] = model.predict(
                            ordered.iloc[scored_index[index + 1:]].loc[:, FEATURES]
                        ).astype(float)
            elif fired:
                alarm_dates.append(day)
        since_refit += 1

    report["adaptation"] = {
        "window_days": ADAPT_WINDOW_DAYS,
        "cooldown_days": ADAPT_COOLDOWN_DAYS,
        "refit_count": len(refit_dates),
        "last_refit_date": None if not refit_dates else refit_dates[-1].date().isoformat(),
        "price_guess_updated": bool(refit_dates),
    }
    report["gate"] = _gate_payload(
        absolute[:filled],
        list(dates.iloc[:filled]),
        alarm_dates,
        calibration,
    )


def _gate_payload(
    absolute: np.ndarray,
    dates: list[pd.Timestamp],
    alarm_dates: list[pd.Timestamp],
    calibration: list[float],
) -> dict:
    if len(absolute) < 30 or len(calibration) < 2:
        return _empty_gate()
    reference, _std = reference_stats(calibration)
    if reference <= 1e-12:
        return _empty_gate()
    recent = float(np.mean(absolute[-30:]))
    ratio = recent / reference
    day = pd.Timestamp(dates[-1])
    recent_alarms = sum(day - pd.Timedelta(days=60) < alarm <= day for alarm in alarm_dates)
    return {
        "status": gate_decision(ratio, recent_alarms),
        "error_ratio": _round_optional(ratio),
        "recent_alarm_count": int(recent_alarms),
        "caution_ratio": GATE_CAUTION_RATIO,
        "withhold_ratio": GATE_WITHHOLD_RATIO,
    }


def _empty_adaptation() -> dict:
    return {
        "window_days": ADAPT_WINDOW_DAYS,
        "cooldown_days": ADAPT_COOLDOWN_DAYS,
        "refit_count": 0,
        "last_refit_date": None,
        "price_guess_updated": False,
    }


def _empty_gate() -> dict:
    return {
        "status": "unavailable",
        "error_ratio": None,
        "recent_alarm_count": 0,
        "caution_ratio": GATE_CAUTION_RATIO,
        "withhold_ratio": GATE_WITHHOLD_RATIO,
    }
