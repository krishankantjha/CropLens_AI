"""Measured cells for the residual-detection, adaptation, and gate tables.

Window length is chosen by 2024 rolling MAE. Gate thresholds are chosen on the
post-calibration part of 2024. Detection labels are the paper's evaluation-only
high-error event and are not shown to a detector.
"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", category=UserWarning)

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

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
    run_adwin,
    run_page_hinkley,
    run_rolling_threshold,
)
from backend.app.services.ridge_residual_monitor import (
    TARGET_COLUMN,
    _fit_fixed_ridge,
    split_fixed_ridge_frames,
)

DATA_PATH = ROOT / "data" / "processed" / "features_master.parquet"
OUTPUT_PATH = ROOT / "reports" / "model_evaluation" / "result_tables.json"
FEATURES = list(MODEL_FEATURE_COLUMNS)
WINDOWS = (120, 240, 365)
MATCH_DAYS = 60
ONSET_MULTIPLE = 1.5
WITHHELD_CAP = 0.20
FLAGGED_CAP = 0.40
TAU_C_GRID = (1.0, 1.25, 1.5, 2.0)
TAU_A_GRID = (1.5, 2.0, 2.5, 3.0)
CALIBRATION_CUTOFF = pd.Timestamp(CALIBRATION_END)


def _round(value: float, digits: int) -> float:
    return round(float(value), digits)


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


def _year_metrics(actual: np.ndarray, prediction: np.ndarray, dates: np.ndarray, year: int) -> dict[str, float]:
    chosen = pd.to_datetime(dates).year == year
    error = actual[chosen] - prediction[chosen]
    return {
        "mae": _round(np.mean(np.abs(error)), 2),
        "rmse": _round(np.sqrt(np.mean(error ** 2)), 2),
        "rows": int(chosen.sum()),
    }


def _post60_mask(dates: np.ndarray, alarms: list[pd.Timestamp]) -> np.ndarray:
    stamp = pd.to_datetime(dates)
    chosen = np.zeros(len(stamp), dtype=bool)
    for alarm in alarms:
        end = pd.Timestamp(alarm) + pd.Timedelta(days=MATCH_DAYS)
        chosen |= (stamp > pd.Timestamp(alarm)) & (stamp <= end) & (stamp.year == 2025)
    return chosen


def _predict(model, frame: pd.DataFrame) -> np.ndarray:
    return model.predict(frame.loc[:, FEATURES]).astype(float)


def _rolling(ordered: pd.DataFrame, global_model, window: int, scored_index: np.ndarray):
    prediction = np.empty(len(scored_index), dtype=float)
    model = global_model
    cursor = 0
    since_refit = 0
    refits: list[pd.Timestamp] = []
    while cursor < len(scored_index):
        if since_refit >= 30:
            history = ordered.iloc[: int(scored_index[cursor])].tail(window)
            if len(history) >= 30:
                model = _fit_fixed_ridge(history)
                refits.append(pd.Timestamp(ordered.at[int(scored_index[cursor]), "date"]))
            since_refit = 0
        end = min(cursor + (30 - since_refit), len(scored_index))
        block = ordered.iloc[scored_index[cursor:end]]
        prediction[cursor:end] = _predict(model, block)
        since_refit += end - cursor
        cursor = end
    return prediction, refits


def _drift(ordered: pd.DataFrame, global_model, window: int, scored_index: np.ndarray, kind: str):
    prediction = _predict(global_model, ordered.iloc[scored_index])
    actual = ordered.iloc[scored_index][TARGET_COLUMN].to_numpy(dtype=float)
    dates = pd.to_datetime(ordered.iloc[scored_index]["date"]).to_numpy()
    calibration: list[float] = []
    detector = None
    monitoring = False
    since_refit = 0
    model = global_model
    alarms: list[pd.Timestamp] = []
    alarm_flags = np.zeros(len(scored_index), dtype=bool)
    refits: list[pd.Timestamp] = []
    for index, position in enumerate(scored_index):
        day = pd.Timestamp(dates[index])
        absolute = abs(float(actual[index] - prediction[index]))
        if day <= CALIBRATION_CUTOFF:
            calibration.append(absolute)
        else:
            if not monitoring:
                mean, std = reference_stats(calibration)
                detector = _Detector(kind, mean, std)
                monitoring = True
            fired = detector.update(absolute)
            if fired:
                alarms.append(day)
                alarm_flags[index] = True
                if since_refit >= 30:
                    history = ordered.iloc[: int(position) + 1].tail(window)
                    if len(history) >= 30:
                        model = _fit_fixed_ridge(history)
                        refits.append(day)
                        since_refit = 0
                        if index + 1 < len(scored_index):
                            prediction[index + 1:] = _predict(model, ordered.iloc[scored_index[index + 1:]])
        since_refit += 1
    return prediction, actual, dates, alarms, alarm_flags, refits, calibration


def _onsets(dates: pd.DatetimeIndex, absolute: np.ndarray, reference: float) -> list[pd.Timestamp]:
    found: list[pd.Timestamp] = []
    index = 0
    limit = ONSET_MULTIPLE * reference
    while index + 7 <= len(absolute):
        if float(np.mean(absolute[index:index + 7])) > limit:
            found.append(pd.Timestamp(dates[index]))
            index += MATCH_DAYS
        else:
            index += 1
    return found


def _score_detector(packs: list[dict], name: str) -> dict[str, float]:
    delays: list[int] = []
    onsets = 0
    detected = 0
    alarms = 0
    true_positive_alarms = 0
    for pack in packs:
        onset_days = pack["onsets"]
        alarm_days = pack["alarms"][name]
        onsets += len(onset_days)
        alarms += len(alarm_days)
        windows = [(onset, onset + pd.Timedelta(days=MATCH_DAYS)) for onset in onset_days]
        for onset, end in windows:
            hits = [alarm for alarm in alarm_days if onset <= alarm <= end]
            if hits:
                detected += 1
                delays.append(int((min(hits) - onset).days))
            else:
                delays.append(MATCH_DAYS)
        for alarm in alarm_days:
            if any(start <= alarm <= end for start, end in windows):
                true_positive_alarms += 1
    false_alarms = alarms - true_positive_alarms
    recall = detected / onsets if onsets else 1.0
    precision = true_positive_alarms / alarms if alarms else (1.0 if onsets == 0 else 0.0)
    return {
        "recall": _round(recall, 3),
        "median_delay_days": _round(float(np.median(delays)) if delays else 0.0, 1),
        "precision": _round(precision, 3),
        "false_alarm_rate_per_year": _round(false_alarms / len(packs), 3),
        "onsets": onsets,
        "detected_onsets": detected,
        "alarms": alarms,
        "true_positive_alarms": true_positive_alarms,
    }


def _gate_rows(absolute: np.ndarray, dates: np.ndarray, alarm_flags: np.ndarray, reference: float) -> pd.DataFrame:
    count = len(absolute)
    cumulative = np.cumsum(absolute)
    rho = np.full(count, np.nan)
    high = np.full(count, np.nan)
    drift_count = np.zeros(count, dtype=int)
    alarm_dates = [pd.Timestamp(dates[index]) for index in np.flatnonzero(alarm_flags)]
    stamp = pd.to_datetime(dates)
    for index in range(count):
        if index >= 29:
            start = cumulative[index - 30] if index >= 30 else 0.0
            rho[index] = float((cumulative[index] - start) / (30.0 * reference))
        if index + 7 < count:
            future = cumulative[index + 7] - cumulative[index]
            high[index] = float(future / 7.0 > ONSET_MULTIPLE * reference)
        day = stamp[index]
        drift_count[index] = sum(day - pd.Timedelta(days=60) < alarm <= day for alarm in alarm_dates)
    return pd.DataFrame({
        "date": stamp,
        "abs_error": absolute,
        "rho": rho,
        "drift_count": drift_count,
        "high_error": high,
    })


def _status(rho: float, drift_count: int, tau_c: float, tau_a: float, mode: str) -> str:
    if mode == "drift":
        if drift_count >= 2:
            return "abstain"
        if drift_count >= 1:
            return "caution"
        return "normal"
    if mode == "error":
        drift_count = 0
    if rho >= tau_a or (drift_count >= 2 and rho >= tau_c):
        return "abstain"
    if rho >= tau_c or drift_count >= 1:
        return "caution"
    return "normal"


def _evaluate_gate(frame: pd.DataFrame, tau_c: float, tau_a: float, mode: str) -> dict[str, float]:
    usable = frame.dropna(subset=["rho", "high_error"])
    if usable.empty:
        return {"flag_pct": 0.0, "withhold_pct": 0.0, "precision": 0.0, "recall": 0.0, "mae_pass": 0.0, "rows": 0}
    statuses = [
        _status(float(rho), int(count), tau_c, tau_a, mode)
        for rho, count in zip(usable["rho"], usable["drift_count"])
    ]
    status = np.array(statuses)
    labels = usable["high_error"].to_numpy(dtype=float) >= 0.5
    withheld = status == "abstain"
    true_positive = int(np.sum(withheld & labels))
    precision = true_positive / int(np.sum(withheld)) if withheld.any() else 0.0
    recall = true_positive / int(np.sum(labels)) if labels.any() else 1.0
    passed = usable.loc[~withheld, "abs_error"]
    return {
        "flag_pct": _round(100.0 * np.mean(status != "normal"), 2),
        "withhold_pct": _round(100.0 * np.mean(withheld), 2),
        "precision": _round(precision, 3),
        "recall": _round(recall, 3),
        "mae_pass": _round(passed.mean() if len(passed) else 0.0, 2),
        "rows": int(len(usable)),
    }


def _f1(precision: float, recall: float) -> float:
    if precision + recall == 0:
        return 0.0
    return 2.0 * precision * recall / (precision + recall)


def _policy(actual, prediction, dates, refits, series_windows) -> dict:
    test = _year_metrics(actual, prediction, dates, 2025)
    chosen_errors = []
    for series_dates, series_absolute, series_alarms in series_windows:
        mask = _post60_mask(series_dates, series_alarms)
        if mask.any():
            chosen_errors.append(series_absolute[mask])
    if chosen_errors:
        pooled = np.concatenate(chosen_errors)
        post_mae = _round(np.mean(pooled), 2)
        post_rows = int(pooled.size)
        post_empty = False
    else:
        post_mae = test["mae"]
        post_rows = 0
        post_empty = True
    return {
        "mae": test["mae"],
        "rmse": test["rmse"],
        "retrains_2025": int(sum(pd.Timestamp(day).year == 2025 for day in refits)),
        "post60_mae": post_mae,
        "post60_rows": post_rows,
        "post60_empty": post_empty,
    }


def main() -> int:
    if not DATA_PATH.exists():
        print(f"Missing {DATA_PATH}")
        return 2
    print("loading", flush=True)
    raw = pd.read_parquet(DATA_PATH)
    train, later = split_fixed_ridge_frames(raw)
    global_model = _fit_fixed_ridge(train)
    later = later.copy()
    later["prediction"] = _predict(global_model, later)
    later["actual"] = later[TARGET_COLUMN].to_numpy(dtype=float)
    later["abs_error"] = np.abs(later["actual"] - later["prediction"])
    fixed_test = _year_metrics(
        later["actual"].to_numpy(dtype=float),
        later["prediction"].to_numpy(dtype=float),
        later["date"].to_numpy(),
        2025,
    )
    print("fixed 2025", fixed_test, flush=True)

    full = pd.concat([train, later.drop(columns=["prediction", "actual", "abs_error"])], ignore_index=True)
    detection_packs = []
    alarm_totals = {name: 0 for name in ("page_hinkley", "adwin", "rolling_threshold")}
    series_with_alarm = {name: 0 for name in alarm_totals}
    for (commodity, market), group in later.groupby(["commodity", "market"], sort=False):
        ordered = group.sort_values("date")
        calibration = ordered[ordered["date"] <= CALIBRATION_CUTOFF]
        monitored = ordered[ordered["date"] > CALIBRATION_CUTOFF]
        mean, std = reference_stats(calibration["abs_error"].astype(float).tolist())
        stream = monitored["abs_error"].astype(float).tolist()
        stream_dates = list(pd.to_datetime(monitored["date"]))
        alarms = {}
        for name, runner in (
            ("page_hinkley", run_page_hinkley),
            ("adwin", run_adwin),
            ("rolling_threshold", run_rolling_threshold),
        ):
            result = runner(stream, mean, std)
            dated = [stream_dates[index] for index in result.alarm_positions if stream_dates[index].year == 2025]
            alarms[name] = dated
            alarm_totals[name] += len(dated)
            series_with_alarm[name] += int(bool(dated))
        year = ordered[ordered["date"].dt.year == 2025]
        detection_packs.append({
            "commodity": str(commodity),
            "market": str(market),
            "onsets": _onsets(
                pd.DatetimeIndex(year["date"]),
                year["abs_error"].to_numpy(dtype=float),
                mean,
            ),
            "alarms": alarms,
        })
    detection = {
        name: _score_detector(detection_packs, name)
        for name in alarm_totals
    }
    print("detection", json.dumps(detection), flush=True)
    print("alarm totals", alarm_totals, series_with_alarm, flush=True)

    groups = [
        (key, frame.sort_values("date").reset_index(drop=True))
        for key, frame in full.groupby(["commodity", "market"], sort=False)
    ]
    prepared = []
    for key, ordered in groups:
        scored_index = np.flatnonzero(ordered["date"].to_numpy() > np.datetime64("2023-12-31"))
        prepared.append((key, ordered, scored_index))

    rolling_by_window = {}
    for window in WINDOWS:
        print("rolling", window, flush=True)
        actual_parts = []
        prediction_parts = []
        date_parts = []
        refits = []
        for _key, ordered, scored_index in prepared:
            prediction, series_refits = _rolling(ordered, global_model, window, scored_index)
            block = ordered.iloc[scored_index]
            actual_parts.append(block[TARGET_COLUMN].to_numpy(dtype=float))
            prediction_parts.append(prediction)
            date_parts.append(block["date"].to_numpy())
            refits.extend(series_refits)
        actual = np.concatenate(actual_parts)
        prediction = np.concatenate(prediction_parts)
        dates = np.concatenate(date_parts)
        rolling_by_window[window] = {
            "mae_2024": _year_metrics(actual, prediction, dates, 2024)["mae"],
            "policy": _policy(actual, prediction, dates, refits, []),
        }
    chosen_window = min(WINDOWS, key=lambda item: rolling_by_window[item]["mae_2024"])
    print("chosen window", chosen_window, flush=True)

    policies = {
        "fixed": _policy(
            later["actual"].to_numpy(dtype=float),
            later["prediction"].to_numpy(dtype=float),
            later["date"].to_numpy(),
            [],
            [],
        ),
        "rolling": rolling_by_window[chosen_window]["policy"],
    }
    drift_names = {
        "page_hinkley": "drift_page_hinkley",
        "adwin": "drift_adwin",
        "rolling_threshold": "drift_threshold",
    }
    ph_frames = []
    for kind, policy_name in drift_names.items():
        print("drift", kind, flush=True)
        actual_parts = []
        prediction_parts = []
        date_parts = []
        refits = []
        series_windows = []
        for _key, ordered, scored_index in prepared:
            prediction, actual, dates, series_alarms, flags, series_refits, calibration = _drift(
                ordered, global_model, chosen_window, scored_index, kind
            )
            actual_parts.append(actual)
            prediction_parts.append(prediction)
            date_parts.append(dates)
            refits.extend(series_refits)
            series_windows.append((dates, np.abs(actual - prediction), series_alarms))
            if kind == "page_hinkley":
                reference, _std = reference_stats(calibration)
                ph_frames.append(_gate_rows(series_windows[-1][1], dates, flags, reference))
        policies[policy_name] = _policy(
            np.concatenate(actual_parts),
            np.concatenate(prediction_parts),
            np.concatenate(date_parts),
            refits,
            series_windows,
        )
        print(policy_name, policies[policy_name], flush=True)

    ph_all = pd.concat(ph_frames, ignore_index=True)
    selection = ph_all[(ph_all["date"] > CALIBRATION_CUTOFF) & (ph_all["date"].dt.year == 2024)]
    best = None
    for tau_c in TAU_C_GRID:
        for tau_a in TAU_A_GRID:
            if tau_a <= tau_c:
                continue
            scored = _evaluate_gate(selection, tau_c, tau_a, "full")
            if scored["withhold_pct"] / 100.0 > WITHHELD_CAP or scored["flag_pct"] / 100.0 > FLAGGED_CAP:
                continue
            quality = _f1(scored["precision"], scored["recall"])
            if best is None or quality > best[0]:
                best = (quality, tau_c, tau_a, scored)
    if best is None:
        tau_c, tau_a, cap_met, selection_score = 1.25, 2.0, False, None
    else:
        _quality, tau_c, tau_a, selection_score = best
        cap_met = True
    test_rows = ph_all[ph_all["date"].dt.year == 2025]
    no_gate = _evaluate_gate(test_rows, 10.0, 10.0, "error")
    no_gate["flag_pct"] = 0.0
    no_gate["withhold_pct"] = 0.0
    no_gate["precision"] = 0.0
    no_gate["recall"] = 0.0
    gate = {
        "tau_c": tau_c,
        "tau_a": tau_a,
        "withheld_cap": WITHHELD_CAP,
        "flagged_cap": FLAGGED_CAP,
        "cap_met_on_2024": cap_met,
        "selection_2024": selection_score,
        "no_gate": no_gate,
        "error_only": _evaluate_gate(test_rows, tau_c, tau_a, "error"),
        "drift_only": _evaluate_gate(test_rows, tau_c, tau_a, "drift"),
        "full": _evaluate_gate(test_rows, tau_c, tau_a, "full"),
    }
    payload = {
        "fixed_2025": fixed_test,
        "calibration_rows": int(((later["date"] >= "2024-01-01") & (later["date"] <= CALIBRATION_CUTOFF)).sum()),
        "chosen_window_days": int(chosen_window),
        "rolling_2024_mae_by_window": {str(key): value["mae_2024"] for key, value in rolling_by_window.items()},
        "alarm_counts_2025": alarm_totals,
        "alarm_series_2025": series_with_alarm,
        "detection": detection,
        "policies": policies,
        "gate": gate,
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
