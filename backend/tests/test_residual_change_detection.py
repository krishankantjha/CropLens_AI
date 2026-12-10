"""RQ1 detector tests. Synthetic streams only; they are not mandi results."""

from datetime import date

import numpy as np
import pandas as pd
import pytest

from backend.app.services.canonical_features import MODEL_FEATURE_COLUMNS
from backend.app.services.residual_change_detection import (
    ADWIN_CUT_STRIDE,
    ADWIN_MAX_WINDOW,
    ADWIN_MIN_SIDE,
    CALIBRATION_END,
    CALIBRATION_START,
    PAGE_HINKLEY_DELTA,
    REESTIMATION_OBSERVATIONS,
    ROLLING_WINDOW,
    qualitative_window_lags,
    run_adwin,
    run_page_hinkley,
    run_rolling_threshold,
    score_labeled_detection,
    select_page_hinkley_constants,
    select_rolling_coefficient,
)
from backend.app.services.residual_adaptation import (
    gate_decision,
    refit_allowed,
    training_window,
)
from backend.app.services.ridge_residual_monitor import (
    clear_residual_monitor_cache,
    monitor_market,
    split_fixed_ridge_frames,
)


def test_protocol_windows_match_rq1_specification():
    assert (CALIBRATION_END - CALIBRATION_START).days + 1 == 180
    assert CALIBRATION_START == date(2024, 1, 1)
    assert CALIBRATION_END == date(2024, 6, 28)
    assert REESTIMATION_OBSERVATIONS == 30
    assert ROLLING_WINDOW == 30
    assert ADWIN_MAX_WINDOW == 300
    assert ADWIN_MIN_SIDE == 20
    assert ADWIN_CUT_STRIDE == 5


def test_page_hinkley_alarms_on_a_sustained_increase_only():
    result = run_page_hinkley([0.0, 0.0, 2.0, 2.0], 0.0, 1.0, delta=0.5, threshold=1.0)
    assert result.alarm_positions == (2,)
    assert result.status == "reestimating_reference"
    decrease = run_page_hinkley([0.0] * 40, 5.0, 1.0, delta=PAGE_HINKLEY_DELTA, threshold=5.0)
    assert decrease.alarm_positions == ()
    assert decrease.status == "monitoring"


def test_page_hinkley_reestimates_reference_before_the_next_alarm():
    stream = [1.0] + [5.0] * 30 + [5.0] * 10
    result = run_page_hinkley(stream, 0.0, 1.0, delta=0.0, threshold=0.1)
    assert result.alarm_positions == (0,)
    assert result.status == "monitoring"
    assert result.reference_mean == pytest.approx(5.0)


def test_rolling_threshold_uses_a_strict_30_observation_limit():
    scale = float(np.sqrt(30))
    quiet = run_rolling_threshold([1.0] * 30, 0.0, scale, coefficient=1.0)
    loud = run_rolling_threshold([1.01] * 30, 0.0, scale, coefficient=1.0)
    assert quiet.alarm_positions == ()
    assert loud.alarm_positions == (29,)


def test_adwin_detects_a_level_shift_and_ignores_a_constant_stream():
    constant = run_adwin([1.0] * 200, 1.0, 0.1, delta=0.05)
    shifted = run_adwin([1.0] * 100 + [4.0] * 100, 1.0, 0.1, delta=0.05)
    assert constant.alarm_positions == ()
    assert shifted.alarm_positions
    assert min(shifted.alarm_positions) >= 100


def test_constant_selection_rejects_2025_and_minimizes_delay():
    change_free = [1.0] * 80
    labeled = [1.0] * 40 + [8.0] * 80
    dates_2024 = [date(2024, 7, 1)] * len(labeled)
    chosen = select_page_hinkley_constants(
        change_free,
        labeled,
        40,
        1.0,
        1.0,
        [(0.0, 1.0), (0.0, 10_000.0)],
        false_alarm_cap=0,
        labeled_dates=dates_2024,
    )
    assert chosen == (0.0, 1.0)
    coefficient = select_rolling_coefficient(
        change_free,
        labeled,
        40,
        1.0,
        1.0,
        [0.0, 100.0],
        false_alarm_cap=0,
        labeled_dates=dates_2024,
    )
    assert coefficient == 0.0
    with pytest.raises(ValueError, match="2025"):
        select_page_hinkley_constants(
            change_free,
            labeled,
            40,
            1.0,
            1.0,
            [(0.0, 1.0)],
            false_alarm_cap=0,
            labeled_dates=[date(2025, 1, 2)],
        )


def test_labeled_scores_are_separate_from_qualitative_windows():
    scores = score_labeled_detection([10, 50], [8], monitored_span_days=365.25, match_horizon=30)
    assert scores["recall"] == 1.0
    assert scores["precision"] == 0.5
    assert scores["median_delay_days"] == 2.0
    assert scores["false_alarm_rate_per_year"] == pytest.approx(1.0)
    lags = qualitative_window_lags([date(2021, 10, 11)])
    assert all(row["usable_for_precision_recall"] is False for row in lags)
    rain = next(row for row in lags if row["window"] == "unseasonal_rain")
    assert rain["lag_days"] == 10


def _panel(rows_per_year: dict[int, int], *, price_shift: float = 0.0) -> pd.DataFrame:
    records = []
    cursor = 0
    for year, count in rows_per_year.items():
        start = pd.Timestamp(f"{year}-01-01")
        for offset in range(count):
            day = start + pd.Timedelta(days=offset)
            signal = float(cursor)
            price = 100.0 + signal + (price_shift if year >= 2025 else 0.0)
            row = {
                "date": day,
                "market": "Agra",
                "commodity": "Potato",
                "modal_price": price,
            }
            for position, name in enumerate(MODEL_FEATURE_COLUMNS):
                row[name] = signal if position == 0 else 0.0
            records.append(row)
            cursor += 1
    return pd.DataFrame.from_records(records)


def test_fixed_ridge_training_stops_at_the_end_of_2023():
    frame = _panel({2023: 40, 2024: 200, 2025: 40})
    train, later = split_fixed_ridge_frames(frame)
    assert train["date"].max() <= pd.Timestamp("2023-12-31")
    assert later["date"].min() >= pd.Timestamp("2024-01-01")
    assert 2025 not in set(train["date"].dt.year)


def test_monitor_reports_three_detectors_and_the_follow_up_actions():
    clear_residual_monitor_cache()
    report = monitor_market(_panel({2023: 40, 2024: 220, 2025: 40}), "Potato", "Agra")
    assert report is not None
    assert report["model"].startswith("Fixed Ridge")
    assert report["calibration_observations"] >= 30
    assert [item["detector"] for item in report["detectors"]] == [
        "page_hinkley",
        "adwin",
        "rolling_threshold",
    ]
    assert report["parameters"]["tuned_on_2024"] is False
    assert report["parameters"]["tuned_on_2025"] is False
    assert report["adaptation"]["window_days"] == 365
    assert report["adaptation"]["cooldown_days"] == 30
    assert report["gate"]["status"] in {"normal", "caution", "abstain", "unavailable"}
    assert report["gate"]["caution_ratio"] == 1.25
    assert report["gate"]["withhold_ratio"] == 1.5
    assert "weather" in report["disclaimer"].lower()


def test_monitor_marks_a_series_without_the_2024_reference():
    clear_residual_monitor_cache()
    early = _panel({2023: 40, 2024: 220, 2025: 20})
    late = early.copy()
    extra = _panel({2025: 40})
    extra["commodity"] = "Onion"
    extra["market"] = "Agra"
    combined = pd.concat([late, extra], ignore_index=True)
    report = monitor_market(combined, "Onion", "Agra")
    assert report is not None
    assert {item["status"] for item in report["detectors"]} == {"insufficient_history"}


def test_gate_uses_only_errors_already_seen():
    assert gate_decision(1.0, 0) == "normal"
    assert gate_decision(1.25, 0) == "caution"
    assert gate_decision(1.0, 1) == "caution"
    assert gate_decision(1.24, 2) == "caution"
    assert gate_decision(1.5, 0) == "abstain"
    assert gate_decision(1.25, 2) == "abstain"
    assert refit_allowed(True, 29) is False
    assert refit_allowed(True, 30) is True
    assert refit_allowed(False, 40) is False


def test_training_window_stops_at_the_current_label():
    frame = _panel({2024: 10})
    window = training_window(frame, 4, 3)
    assert len(window) == 3
    assert window["date"].max() == frame.iloc[4]["date"]
    assert window["date"].min() == frame.iloc[2]["date"]


def test_a_price_jump_can_teach_the_guess_again():
    clear_residual_monitor_cache()
    report = monitor_market(
        _panel({2023: 80, 2024: 220, 2025: 80}, price_shift=5000),
        "Potato",
        "Agra",
    )
    assert report is not None
    assert report["adaptation"]["price_guess_updated"] is True
    assert report["adaptation"]["refit_count"] >= 1
    dates = pd.to_datetime(report["adaptation"]["last_refit_date"])
    assert dates >= pd.Timestamp("2024-06-29")
    assert report["gate"]["status"] in {"normal", "caution", "abstain"}
