"""
RQ1 residual change detectors for the fixed Ridge forecast-error stream.

Three monitors from the CropLens drift manuscript, and nothing else:
Page–Hinkley, a simplified ADWIN-style test, and a 30-day rolling threshold.
They watch the absolute residual of a model that stays frozen. They do not
refit that model and they do not abstain from a forecast.

An alarm means the absolute-error level has changed relative to the reference.
It is not a supply-shock label.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime
from typing import Iterable, Mapping, Optional, Sequence


# First 180 calendar days of the 2024 validation year, inclusive.
CALIBRATION_START = date(2024, 1, 1)
CALIBRATION_END = date(2024, 6, 28)
REESTIMATION_OBSERVATIONS = 30
ROLLING_WINDOW = 30
ADWIN_MAX_WINDOW = 300
ADWIN_MIN_SIDE = 20
ADWIN_CUT_STRIDE = 5
ADWIN_CLIP_MEANS = 6.0

# Protocol defaults. Delay-minimizing selection on labeled 2024 residuals has
# not been run, and these values must not be replaced using 2025 outcomes.
PAGE_HINKLEY_DELTA = 0.5
PAGE_HINKLEY_LAMBDA = 50.0
ADWIN_DELTA = 0.05
ROLLING_THRESHOLD_C = 3.0

QUALITATIVE_DISRUPTION_WINDOWS = (
    ("covid_transport_halt", date(2020, 3, 1), date(2020, 5, 31)),
    ("unseasonal_rain", date(2021, 10, 1), date(2021, 11, 30)),
    ("terminal_heatwave", date(2022, 2, 1), date(2022, 3, 31)),
    ("monsoon_supply_deficit", date(2023, 7, 1), date(2023, 8, 31)),
)


@dataclass(frozen=True)
class DetectorResult:
    detector: str
    status: str
    alarm_active: bool
    alarm_positions: tuple[int, ...]
    reference_mean: Optional[float]
    reference_std: Optional[float]
    latest_value: Optional[float]
    monitored_observations: int
    parameters: Mapping[str, float]


def reference_stats(values: Sequence[float]) -> tuple[float, float]:
    """Mean and sample standard deviation of a calibration window."""
    if len(values) < 2:
        raise ValueError("A reference window needs at least two observations.")
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / (len(values) - 1)
    return mean, math.sqrt(max(variance, 0.0))


def _standardized(value: float, mean: float, std: float) -> float:
    if std <= 1e-12:
        if abs(value - mean) <= 1e-12:
            return 0.0
        return math.copysign(1e6, value - mean)
    return (value - mean) / std


def _sample_variance(values: Sequence[float]) -> float:
    count = len(values)
    if count < 2:
        return 0.0
    mean = sum(values) / count
    return sum((value - mean) ** 2 for value in values) / (count - 1)


def adwin_cut_bound(left: Sequence[float], right: Sequence[float], delta: float) -> float:
    """Bernstein-style ADWIN cut bound on a clipped unit-interval stream.

    The manuscript prints the variance term under a radical and the (2/3m) term
    on the following line. The second term is kept outside the square root,
    which is the standard ADWIN bound and the only form that stays in the same
    units as a [0, 1] stream.
    """
    n0 = len(left)
    n1 = len(right)
    n = n0 + n1
    if delta <= 0:
        raise ValueError("ADWIN delta must be positive.")
    if n0 < 2 or n1 < 2:
        return math.inf
    delta_prime = delta / math.log(n)
    if not 0.0 < delta_prime < 2.0:
        return math.inf
    harmonic_m = 1.0 / ((1.0 / n0) + (1.0 / n1))
    variance = ((n0 - 1) * _sample_variance(left) + (n1 - 1) * _sample_variance(right)) / (n - 2)
    variance = max(variance, 0.0)
    ln_term = math.log(2.0 / delta_prime)
    return math.sqrt((2.0 * variance * ln_term) / harmonic_m) + (2.0 / 3.0) * ln_term / harmonic_m


def _clip_to_unit_interval(value: float, reference_mean: float) -> float:
    cap = ADWIN_CLIP_MEANS * reference_mean
    if cap <= 1e-12:
        cap = 1e-12
    clipped = min(max(value, 0.0), cap)
    return clipped / cap


def _finish(
    detector: str,
    alarms: list[int],
    *,
    phase: str,
    mean: Optional[float],
    std: Optional[float],
    stream: Sequence[float],
    parameters: Mapping[str, float],
) -> DetectorResult:
    if phase == "reestimate":
        status = "reestimating_reference"
        alarm_active = True
    elif alarms and alarms[-1] == len(stream) - 1 and stream:
        status = "alarm"
        alarm_active = True
    else:
        status = "monitoring"
        alarm_active = False
    return DetectorResult(
        detector=detector,
        status=status,
        alarm_active=alarm_active,
        alarm_positions=tuple(alarms),
        reference_mean=mean,
        reference_std=std,
        latest_value=stream[-1] if stream else None,
        monitored_observations=len(stream),
        parameters=dict(parameters),
    )


def run_page_hinkley(
    stream: Sequence[float],
    mean: float,
    std: float,
    *,
    delta: float = PAGE_HINKLEY_DELTA,
    threshold: float = PAGE_HINKLEY_LAMBDA,
) -> DetectorResult:
    """One-sided Page–Hinkley on a standardized absolute-residual stream.

    g_t = max{0, g_(t-1) + (x_t - mu) / sigma - delta}, alarm if g_t > lambda.
    After an alarm, mu and sigma are re-estimated on the next 30 observations.
    """
    if delta < 0 or threshold <= 0:
        raise ValueError("Page–Hinkley delta must be non-negative and lambda must be positive.")
    alarms: list[int] = []
    phase = "monitor"
    buffer: list[float] = []
    statistic = 0.0
    active_mean = float(mean)
    active_std = float(std)
    for index, value in enumerate(stream):
        if phase == "reestimate":
            buffer.append(float(value))
            if len(buffer) >= REESTIMATION_OBSERVATIONS:
                active_mean, active_std = reference_stats(buffer)
                buffer = []
                statistic = 0.0
                phase = "monitor"
            continue
        standardized = _standardized(float(value), active_mean, active_std)
        statistic = max(0.0, statistic + standardized - delta)
        if statistic > threshold:
            alarms.append(index)
            phase = "reestimate"
            buffer = []
            statistic = 0.0
    return _finish(
        "page_hinkley",
        alarms,
        phase=phase,
        mean=active_mean,
        std=active_std,
        stream=stream,
        parameters={"delta": delta, "lambda": threshold},
    )


def run_rolling_threshold(
    stream: Sequence[float],
    mean: float,
    std: float,
    *,
    coefficient: float = ROLLING_THRESHOLD_C,
) -> DetectorResult:
    """Alarm when the 30-observation mean exceeds mu + c * sigma / sqrt(30)."""
    if coefficient < 0:
        raise ValueError("Rolling-threshold coefficient must be non-negative.")
    alarms: list[int] = []
    phase = "monitor"
    buffer: list[float] = []
    window: list[float] = []
    active_mean = float(mean)
    active_std = float(std)
    for index, value in enumerate(stream):
        observed = float(value)
        if phase == "reestimate":
            buffer.append(observed)
            if len(buffer) >= REESTIMATION_OBSERVATIONS:
                active_mean, active_std = reference_stats(buffer)
                buffer = []
                window = []
                phase = "monitor"
            continue
        window.append(observed)
        if len(window) > ROLLING_WINDOW:
            window.pop(0)
        if len(window) < ROLLING_WINDOW:
            continue
        rolling_mean = sum(window) / ROLLING_WINDOW
        limit = active_mean + coefficient * active_std / math.sqrt(ROLLING_WINDOW)
        if rolling_mean > limit:
            alarms.append(index)
            phase = "reestimate"
            buffer = []
            window = []
    return _finish(
        "rolling_threshold",
        alarms,
        phase=phase,
        mean=active_mean,
        std=active_std,
        stream=stream,
        parameters={"c": coefficient, "window": float(ROLLING_WINDOW)},
    )


def _adwin_alarm(window: Sequence[float], delta: float) -> bool:
    count = len(window)
    if count < ADWIN_MIN_SIDE * 2:
        return False
    last_cut = count - ADWIN_MIN_SIDE
    for left_count in range(ADWIN_MIN_SIDE, last_cut + 1, ADWIN_CUT_STRIDE):
        left = window[:left_count]
        right = window[left_count:]
        if len(right) < ADWIN_MIN_SIDE:
            continue
        difference = abs((sum(right) / len(right)) - (sum(left) / len(left)))
        if difference > adwin_cut_bound(left, right, delta):
            return True
    return False


def run_adwin(
    stream: Sequence[float],
    mean: float,
    std: float,
    *,
    delta: float = ADWIN_DELTA,
) -> DetectorResult:
    """Simplified ADWIN: bounded window, cuts every five samples, 20 per side.

    Inputs are clipped at six reference means and scaled to [0, 1] so the
    Hoeffding/Bernstein bound applies. This is not Bifet and Gavaldà's
    exponential-histogram algorithm. After an alarm, the reference is
    re-estimated on the next 30 raw observations.
    """
    if delta <= 0:
        raise ValueError("ADWIN delta must be positive.")
    alarms: list[int] = []
    phase = "monitor"
    buffer: list[float] = []
    window: list[float] = []
    since_check = 0
    active_mean = float(mean)
    active_std = float(std)
    for index, value in enumerate(stream):
        observed = float(value)
        if phase == "reestimate":
            buffer.append(observed)
            if len(buffer) >= REESTIMATION_OBSERVATIONS:
                active_mean, active_std = reference_stats(buffer)
                buffer = []
                window = []
                since_check = 0
                phase = "monitor"
            continue
        window.append(_clip_to_unit_interval(observed, active_mean))
        if len(window) > ADWIN_MAX_WINDOW:
            window = window[-ADWIN_MAX_WINDOW:]
        since_check += 1
        if since_check < ADWIN_CUT_STRIDE:
            continue
        since_check = 0
        if _adwin_alarm(window, delta):
            alarms.append(index)
            phase = "reestimate"
            buffer = []
            window = []
            since_check = 0
    return _finish(
        "adwin",
        alarms,
        phase=phase,
        mean=active_mean,
        std=active_std,
        stream=stream,
        parameters={"delta": delta},
    )


def _as_dates(values: Optional[Sequence[object]]) -> Optional[list[date]]:
    if values is None:
        return None
    parsed: list[date] = []
    for value in values:
        if isinstance(value, datetime):
            parsed.append(value.date())
        elif isinstance(value, date):
            parsed.append(value)
        else:
            parsed.append(date.fromisoformat(str(value)[:10]))
    return parsed


def _assert_not_tuned_on_2025(dates: Optional[Sequence[object]]) -> None:
    parsed = _as_dates(dates)
    if parsed and any(item.year >= 2025 for item in parsed):
        raise ValueError("Detector constants must be chosen on 2024 only, never on 2025 outcomes.")


def _delay(alarm_positions: Sequence[int], change_index: int, horizon: int) -> Optional[int]:
    for position in alarm_positions:
        if change_index <= position <= change_index + horizon:
            return position - change_index
    return None


def select_page_hinkley_constants(
    change_free: Sequence[float],
    labeled: Sequence[float],
    change_index: int,
    mean: float,
    std: float,
    candidates: Sequence[tuple[float, float]],
    *,
    false_alarm_cap: int,
    match_horizon: int = 180,
    labeled_dates: Optional[Sequence[object]] = None,
) -> Optional[tuple[float, float]]:
    """Pick (delta, lambda) on a pre-2025 labeled stream.

    Candidates above the false-alarm cap are dropped. Among the rest, the
    smallest detection delay wins. Returns None when no candidate qualifies.
    """
    _assert_not_tuned_on_2025(labeled_dates)
    if false_alarm_cap < 0:
        raise ValueError("False-alarm cap cannot be negative.")
    best: Optional[tuple[int, float, float]] = None
    for delta, threshold in candidates:
        false_alarms = len(run_page_hinkley(change_free, mean, std, delta=delta, threshold=threshold).alarm_positions)
        if false_alarms > false_alarm_cap:
            continue
        delay = _delay(
            run_page_hinkley(labeled, mean, std, delta=delta, threshold=threshold).alarm_positions,
            change_index,
            match_horizon,
        )
        if delay is None:
            continue
        if best is None or delay < best[0]:
            best = (delay, delta, threshold)
    if best is None:
        return None
    return best[1], best[2]


def select_rolling_coefficient(
    change_free: Sequence[float],
    labeled: Sequence[float],
    change_index: int,
    mean: float,
    std: float,
    candidates: Sequence[float],
    *,
    false_alarm_cap: int,
    match_horizon: int = 180,
    labeled_dates: Optional[Sequence[object]] = None,
) -> Optional[float]:
    """Pick the rolling-threshold coefficient c under the same 2024-only rule."""
    _assert_not_tuned_on_2025(labeled_dates)
    best: Optional[tuple[int, float]] = None
    for coefficient in candidates:
        false_alarms = len(
            run_rolling_threshold(change_free, mean, std, coefficient=coefficient).alarm_positions
        )
        if false_alarms > false_alarm_cap:
            continue
        delay = _delay(
            run_rolling_threshold(labeled, mean, std, coefficient=coefficient).alarm_positions,
            change_index,
            match_horizon,
        )
        if delay is None:
            continue
        if best is None or delay < best[0]:
            best = (delay, coefficient)
    if best is None:
        return None
    return best[1]


def score_labeled_detection(
    alarm_positions: Sequence[int],
    change_positions: Sequence[int],
    monitored_span_days: float,
    *,
    match_horizon: int = 180,
) -> dict[str, Optional[float]]:
    """Precision, recall, median delay, and false-alarm rate for known error-scale changes.

    Qualitative disruption windows are not valid inputs. Those windows have no
    supervised error-scale label.
    """
    if monitored_span_days <= 0:
        raise ValueError("Monitored span must be positive.")
    matched_delays: list[int] = []
    matched_alarms: set[int] = set()
    for change_at in change_positions:
        delay = _delay(alarm_positions, change_at, match_horizon)
        if delay is None:
            continue
        matched_delays.append(delay)
        matched_alarms.add(change_at + delay)
    false_alarms = [position for position in alarm_positions if position not in matched_alarms]
    detected = len(matched_delays)
    changes = len(change_positions)
    alarms = len(alarm_positions)
    ordered = sorted(matched_delays)
    if not ordered:
        median_delay = None
    else:
        midpoint = len(ordered) // 2
        median_delay = float(ordered[midpoint] if len(ordered) % 2 else (ordered[midpoint - 1] + ordered[midpoint]) / 2)
    years = monitored_span_days / 365.25
    return {
        "recall": (detected / changes) if changes else None,
        "precision": ((alarms - len(false_alarms)) / alarms) if alarms else None,
        "median_delay_days": median_delay,
        "false_alarms": float(len(false_alarms)),
        "false_alarm_rate_per_year": len(false_alarms) / years,
    }


def qualitative_window_lags(
    alarm_dates: Iterable[date],
    windows: Sequence[tuple[str, date, date]] = QUALITATIVE_DISRUPTION_WINDOWS,
) -> list[dict[str, object]]:
    """Days from each qualitative window start to the first later alarm.

    The returned rows are inspection notes. They are not precision or recall.
    """
    ordered = sorted(alarm_dates)
    rows: list[dict[str, object]] = []
    for name, start, end in windows:
        first = next((item for item in ordered if item >= start), None)
        rows.append({
            "window": name,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "first_alarm_date": first.isoformat() if first else None,
            "lag_days": (first - start).days if first else None,
            "usable_for_precision_recall": False,
        })
    return rows
