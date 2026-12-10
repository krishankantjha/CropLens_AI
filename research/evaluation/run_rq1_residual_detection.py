"""Score RQ1 on the local feature panel and write the measured summary.

Precision, recall, and detection delay stay unset. This project has no
documented error-scale change labels, and the 2020–2023 disruption windows
end before residual monitoring starts. The script does not refit Ridge and
does not apply a reliability gate.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.services.residual_change_detection import (  # noqa: E402
    CALIBRATION_END,
    reference_stats,
    run_adwin,
    run_page_hinkley,
    run_rolling_threshold,
)
from backend.app.services.ridge_residual_monitor import (  # noqa: E402
    MIN_CALIBRATION_OBSERVATIONS,
    TARGET_COLUMN,
    _fit_fixed_ridge,
    split_fixed_ridge_frames,
)

DATA_PATH = ROOT / "data" / "processed" / "features_master.parquet"
OUTPUT_PATH = ROOT / "reports" / "model_evaluation" / "rq1_detection_summary.json"
DETECTORS = (
    ("page_hinkley", run_page_hinkley),
    ("adwin", run_adwin),
    ("rolling_threshold", run_rolling_threshold),
)


def _metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    error = actual - predicted
    denom = np.clip(np.abs(actual), 1e-8, None)
    return {
        "rows": int(len(actual)),
        "mae_rs_qtl": round(float(np.mean(np.abs(error))), 2),
        "rmse_rs_qtl": round(float(np.sqrt(np.mean(error ** 2))), 2),
        "mape_pct": round(float(np.mean(np.abs(error) / denom) * 100.0), 2),
    }


def main() -> int:
    if not DATA_PATH.exists():
        print(f"Canonical panel not found at {DATA_PATH}. No RQ1 table was written.")
        return 2

    frame = pd.read_parquet(DATA_PATH)
    train, later = split_fixed_ridge_frames(frame)
    pipeline = _fit_fixed_ridge(train)
    from backend.app.services.canonical_features import MODEL_FEATURE_COLUMNS

    predictions = pipeline.predict(later.loc[:, list(MODEL_FEATURE_COLUMNS)])
    scored = later.loc[:, ["date", "commodity", "market"]].copy()
    actual = later[TARGET_COLUMN].to_numpy(dtype=float)
    scored["abs_error"] = np.abs(actual - predictions)
    scored["prediction"] = predictions
    scored["actual"] = actual
    test = scored[scored["date"].dt.year == 2025]
    point = _metrics(test["actual"].to_numpy(dtype=float), test["prediction"].to_numpy(dtype=float))

    calibration_end = pd.Timestamp(CALIBRATION_END)
    detector_rows = []
    monitored_series = 0
    skipped_series = 0
    calibration_error_sum = 0.0
    calibration_error_count = 0
    for (_, _), group in scored.groupby(["commodity", "market"], sort=False):
        ordered = group.sort_values("date")
        calibration = ordered[(ordered["date"] >= "2024-01-01") & (ordered["date"] <= calibration_end)]
        monitored = ordered[ordered["date"] > calibration_end]
        if len(calibration) < MIN_CALIBRATION_OBSERVATIONS or monitored.empty:
            skipped_series += 1
            continue
        values = calibration["abs_error"].astype(float).tolist()
        calibration_error_sum += float(sum(values))
        calibration_error_count += len(values)
        mean, std = reference_stats(values)
        stream = monitored["abs_error"].astype(float).tolist()
        dates = list(monitored["date"])
        monitored_series += 1
        test_positions = [index for index, day in enumerate(dates) if day.year == 2025]
        for name, runner in DETECTORS:
            result = runner(stream, mean, std)
            alarms_2025 = [dates[index] for index in result.alarm_positions if dates[index].year == 2025]
            detector_rows.append({
                "commodity": str(ordered["commodity"].iloc[0]),
                "market": str(ordered["market"].iloc[0]),
                "detector": name,
                "alarm_count_2025": len(alarms_2025),
                "first_alarm_2025": alarms_2025[0].date().isoformat() if alarms_2025 else None,
                "monitored_2025_days": len(test_positions),
                "status_at_end": result.status,
            })

    summary_rows = []
    for name, _runner in DETECTORS:
        subset = [row for row in detector_rows if row["detector"] == name]
        alarms = sum(row["alarm_count_2025"] for row in subset)
        alarmed_series = sum(1 for row in subset if row["alarm_count_2025"] > 0)
        series = len(subset)
        summary_rows.append({
            "detector": name,
            "series": series,
            "series_with_alarm": alarmed_series,
            "alarms_2025": alarms,
            "alarms_per_series_year": round(alarms / series, 3) if series else None,
            "recall": None,
            "median_delay_days": None,
            "precision": None,
            "reason_unscored": (
                "No documented error-scale change labels are available. "
                "The 2020-2023 disruption windows end before residual monitoring."
            ),
        })

    payload = {
        "protocol": "RQ1 residual change detection on the fixed 2019-2023 Ridge model",
        "excluded": ["RQ2 drift-triggered retraining", "RQ3 reliability gate"],
        "data_file": "data/processed/features_master.parquet",
        "data_note": (
            "The frozen parquet was not in the workspace. This run rebuilt raw files with "
            "generate_10x10_data.py at seed 42 and then the canonical feature pipeline. "
            "Published Ridge MAE Rs 56.58/qtl remains the frozen-snapshot reference and is "
            "not replaced by this rebuild."
        ),
        "feature_rows": int(len(frame)),
        "labeled_rows": int(len(train) + len(later)),
        "train_rows": int(len(train)),
        "scored_rows_after_2023": int(len(later)),
        "validation_rows_2024": int((later["date"].dt.year == 2024).sum()),
        "calibration_abs_error_mean_rs_qtl": (
            round(calibration_error_sum / calibration_error_count, 2)
            if calibration_error_count else None
        ),
        "calibration_observations": int(calibration_error_count),
        "fixed_ridge_2025": point,
        "published_ridge_2025_reference": {"mae_rs_qtl": 56.58, "rmse_rs_qtl": 113.60, "mape_pct": 1.11},
        "monitored_series": monitored_series,
        "skipped_series": skipped_series,
        "parameters": {
            "page_hinkley_delta": 0.5,
            "page_hinkley_lambda": 50.0,
            "adwin_delta": 0.05,
            "rolling_threshold_c": 3.0,
            "tuned_on_2024": False,
            "tuned_on_2025": False,
        },
        "detectors_2025": summary_rows,
        "alarmed_series_2025": [
            row for row in detector_rows if row["alarm_count_2025"] > 0
        ],
        "precision_recall": None,
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
    print(f"Wrote {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
