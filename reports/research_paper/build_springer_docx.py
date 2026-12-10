"""Build the Springer proceedings .docx from splnproc2510.docm styles."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

TEMPLATE = Path(r"C:\Users\DELL\Downloads\splnproc2510.docm")
OUTPUTS = [
    Path(r"d:\e disk\CropLens\CropLens_AI\reports\research_paper\Aggrawal_CropLensDrift.docx"),
    Path(r"C:\Users\DELL\Downloads\Aggrawal_CropLensDrift.docx"),
]
TABLE_WIDTH = 6889

CITES = {
    "croplens2026": 1,
    "page1954": 2,
    "bifet2007": 3,
    "gama2004": 4,
    "gama2014": 5,
    "lu2019": 6,
    "hamilton1989": 7,
    "hoerl1970": 8,
    "romano2019": 9,
    "gibbs2021": 10,
    "geifman2017": 11,
    "purohit2021": 12,
    "paul2022": 13,
    "guo2020": 14,
}


def C(*keys: str) -> str:
    nums = [str(CITES[key]) for key in keys]
    return "[" + ", ".join(nums) + "]"


ABSTRACT = (
    "The CropLens AI benchmark [1] scores eight forecasters on a frozen 2025 Agmarknet test year. "
    "A regularized linear model wins on point accuracy because daily APMC modal prices are close to a martingale. "
    "That protocol does not say whether a change in forecast error can be detected after deployment, whether reacting to it improves accuracy, or when a forecast should be withheld. "
    "This paper adds three components on the same table, split, and next-day modal-price target: Page–Hinkley, a simplified ADWIN test, and a rolling threshold on the absolute residual of a Ridge model frozen on 2019–2023; "
    "drift-triggered retraining of that model against a frozen fit and a 30-day rolling refit; and a reliability gate that returns normal, caution, or abstain. "
    "On a seed-42 rebuild that keeps the published row contract, 2025 contains 222 evaluation-only high-error onsets. "
    "Page–Hinkley detects none (0 alarms), the simplified ADWIN test detects one (recall 0.005), and the rolling threshold detects 35 (recall 0.158). "
    "Every median delay is censored at 60 days. The frozen Ridge mean absolute error, Rs. 68.14 per quintal, remains the lowest of the five policies. "
    "The gate withholds 3.11% of scored forecasts and recalls 0.062 of the high-error labels. "
    "These figures describe the rebuild. They do not replace the published frozen-snapshot Ridge error of Rs. 56.58 per quintal."
)

BLOCKS: list[tuple] = []


def h1(text: str) -> None:
    BLOCKS.append(("h1", text))


def h2(text: str) -> None:
    BLOCKS.append(("h2", text))


def p(text: str) -> None:
    BLOCKS.append(("p", text))


def ul(items: list[str]) -> None:
    BLOCKS.append(("ul", items))


def runin(lead: str, rest: str) -> None:
    BLOCKS.append(("runin", lead, rest))


def eq(text: str) -> None:
    BLOCKS.append(("eq", text))


def table(caption: str, headers: list[str], rows: list[list[str]], widths: list[int]) -> None:
    BLOCKS.append(("table", caption, headers, rows, widths))


def fig(body: str, caption: str) -> None:
    BLOCKS.append(("fig", body, caption))


def refs(items: list[str]) -> None:
    BLOCKS.append(("refs", items))


h1("Introduction")
p(
    "Wholesale prices in India's APMC mandis are set by daily auction. Arrivals, transport, weather, and procurement policy do not stay fixed, "
    "so a forecaster fitted on 2019–2023 can degrade after a later change in market behaviour. That degradation is invisible if the only reported number is a single held-out year."
)
p(
    f"CropLens AI {C('croplens2026')} fused Agmarknet modal prices and arrivals (via data.gov.in), NASA POWER weather, and Sentinel-2 NDVI into 47 features "
    "for ten commodities and ten mandis (135,404 daily rows, 1 January 2019 to 30 December 2025). On a frozen 2025 test set of 19,240 rows it compared naive persistence, "
    "Ridge regression, XGBoost, CatBoost, LightGBM, LSTM, GRU, and a Temporal Fusion Transformer. Ridge achieved the lowest point error "
    "(MAE Rs. 56.58/quintal, MAPE 1.11% versus persistence MAPE 1.34%). Day-to-day price correlation exceeded 0.97 for every commodity. "
    "Augmented Dickey–Fuller tests failed to reject a unit root at 5% in all ten series. Mondrian group-conditional conformalized quantile regression (CQR) "
    "lifted empirical 80% coverage from 76.69% to 79.49% and removed 652 quantile-crossing violations. Four documented supply disruptions (2020–2023) were inspected qualitatively. "
    "No supervised shock-detection accuracy was claimed."
)
p(
    f"What {C('croplens2026')} leaves open is post-deployment behaviour. The production stack in that work serves LightGBM P10/P50/P90 bands with CQR calibration and an Isolation Forest triage flag. "
    "It does not monitor the residual stream for statistical regime change, does not retrain when such a change is flagged, and does not abstain when recent error is elevated. "
    "A lagged moving-average field named `price_regime_indicator` is one of the 47 features. It is not a residual change detector."
)
p(f"This paper asks three questions that are disjoint from the eight-model leaderboard of {C('croplens2026')}.")
ul([
    "RQ1. How accurately can statistical drift detectors identify a change in the forecast-error stream of a mandi price model?",
    "RQ2. Does drift-triggered retraining improve accuracy or recovery time over a frozen model and a periodic rolling-window refit?",
    "RQ3. Can a reliability gate mark elevated-error periods while keeping most forecasts issuable?",
])
p(f"The contributions, all distinct from {C('croplens2026')}, are:")
ul([
    f"*Regime-change detection on residuals.* Page–Hinkley {C('page1954')}, a simplified ADWIN-style test {C('bifet2007')}, and a rolling-threshold baseline run on |e_t| of the deployed Ridge model and are scored for delay, false alarms, precision, and recall. An alarm is evidence of a statistical change in error level. It is not labelled a supply shock.",
    f"*Drift-triggered adaptation.* Ridge parameters {C('hoerl1970')} are refitted only when a detector fires, using labels already observed at that time, and compared with a model frozen after 2019–2023 and with a refit every 30 days on a trailing window.",
    f"*Forecast reliability gate.* A normal / caution / abstain rule evaluated as a selective-prediction decision {C('geifman2017')}, not as a replacement for the calibrated CQR bands of {C('croplens2026', 'romano2019')}.",
])
p("Section 6 reports that same protocol on a seed-42 rebuild of the panel: alarm counts, precision, recall, and delay against the evaluation-only label H_t, adaptive MAE at the window chosen on 2024, and the reliability gate with its two ablations.")

h1("Related Work")
p(
    f"Concept drift, a change in the joint distribution of inputs and targets, has been surveyed by Gama et al. {C('gama2014')} and Lu et al. {C('lu2019')}. "
    f"Sequential detectors include Page's CUSUM scheme {C('page1954')}, error-rate monitoring in DDM {C('gama2004')}, and ADWIN, which cuts an adaptive window when two sub-windows differ by more than a Hoeffding-type bound {C('bifet2007')}. "
    f"Econometric regime-switching models {C('hamilton1989')} treat regimes as latent states rather than monitoring a residual stream."
)
p(
    f"Adaptive conformal inference {C('gibbs2021')} updates interval levels online under distribution shift. The CQR used in {C('croplens2026', 'romano2019')} relies on exchangeability between the 2024 calibration partition and the 2025 test partition. "
    f"A regime change can violate that assumption. Selective prediction {C('geifman2017')} formalizes abstaining when confidence is low and studies the coverage–risk trade-off, which is the trade-off the gate faces between reliability and forecast availability."
)
p(
    f"Agricultural price studies compare statistical, machine-learning, and deep models on Agmarknet and similar series {C('purohit2021', 'paul2022', 'guo2020')}. "
    f"The review in {C('croplens2026')} notes that they emphasize point-accuracy leaderboards. The contribution of this paper is not a new detector family. "
    "It is a chronological evaluation plan that couples detection delay, retraining cost, downstream forecast error, and an abstention decision on the same CropLens panel, "
    "and that keeps conformal coverage statements separate from the operational decision of whether to issue a forecast at all."
)
p(
    "The three detector families differ in what they assume. Page–Hinkley accumulates deviations from a reference and reacts quickly to sustained shifts but has no window length, so a short burst can cross the threshold. "
    "ADWIN compares adaptively sized sub-windows and typically pays for that care with delay. A rolling threshold is the simplest to explain but ignores serial dependence in the residuals. "
    "Studies of drift in the literature above mostly evaluate detectors on classification streams. Coupling those metrics to mandi forecast error and to abstention, on one chronological protocol, is the evaluation we set out to run."
)
table(
    "Chronological split inherited from [1].",
    ["Split", "Date range", "Rows", "Role in this paper"],
    [
        ["Train", "2019–2023", "96,766", "Initial Ridge fit"],
        ["Validation", "2024", "19,398", "Detector and gate reference; first 180 days calibrate μ0 and σ0"],
        ["Test", "2025", "19,240", "Frozen evaluation of detection, adaptation, and the gate"],
    ],
    [1300, 1500, 1100, 2989],
)

h1("Data Sources and Study Design")
h2("Canonical CropLens Panel")
p(
    f"This paper uses the same frozen snapshot as {C('croplens2026')}: Agmarknet modal prices and arrivals, NASA POWER temperature and rainfall, and Sentinel-2 derived NDVI, joined on (commodity, mandi, date). "
    "Ten commodities (Chilli Red, Gram/Chana, Maize, Mustard, Onion, Paddy/Dhan, Potato, Soyabean, Tomato, Wheat) and ten mandis "
    "(Agra, Azadpur, Farrukhabad, Guntur, Indore, Karnal, Khanna, Kolkata, Lasalgaon, Mathura) yield 135,404 daily rows from 1 January 2019 to 30 December 2025. "
    "The target remains `target_next_day_modal_price`, a strict one-day-ahead modal price in Rs./quintal. The target is not changed to log-returns, because that would break comparability with [1]."
)
p(
    f"The chronological split is Table 1. The 2024 slice is used here to estimate detector reference statistics and to choose gate thresholds. It is the same year {C('croplens2026')} used for CQR calibration. "
    "The 2025 slice is the frozen test year. Random seed 42 is retained for any stochastic procedure that the implementation introduces."
)
p(
    f"Four facts from {C('croplens2026')} shape the design and are not re-estimated here. (1) Near-martingale prices: day-to-day correlation above 0.97 and persistence MAPE 1.34%. "
    "(2) Non-stationarity of all ten modal-price series under ADF at 5%. (3) Uneven CQR calibration across botanical groups (overall 79.49% versus 75.99% for oilseeds and spices at an 80% target). "
    "(4) Uneven spatial error in leave-one-mandi-out validation (MAE Rs. 15.14/quintal at Khanna versus Rs. 276.53 at Azadpur). "
    "The last two motivate measuring reliability against a per-series error reference rather than a pooled one."
)
p(
    f"The four disruption windows logged in {C('croplens2026')} (March–May 2020 COVID transport halt; October–November 2021 unseasonal rain; February–March 2022 terminal heatwave; July–August 2023 monsoon supply deficit) "
    "are candidate windows for qualitative inspection of alarms after the detectors are run. They are not drift labels and are not used to compute precision or recall."
)
h2("What This Paper Does Not Reuse as a Detector")
p(
    f"The Isolation Forest layer of {C('croplens2026')} flags extreme arrival/price days for operational triage. The field `price_regime_indicator` is a lagged moving-average bull/bear feature inside the 47-column store. "
    "Neither is RQ1. CQR P10/P90 bands describe a predictive interval under a calibration assumption. They are not an abstain decision. RQ3 is a different object."
)
fig(
    "Ridge forecast ŷ_{t+1|t} (47 features, no look-ahead) → realised |e_{t+1}| → Page–Hinkley / ADWIN / rolling threshold. "
    "An alarm may refit on the last W days after cooldown κ. The gate combines ρ_t and d_t into normal, caution, or abstain.",
    "Detect–adapt–gate loop. The realised error stream feeds a drift monitor. An alarm may trigger retraining. The gate combines recent error and alarm persistence into an operational status. This figure is a specification, not a measured result.",
)
h2("Status of the New Loop")
p(
    "Page–Hinkley, the simplified ADWIN monitor, drift-triggered Ridge refitting, and the reliability gate were specified for this study and were not part of the original CropLens training code. "
    "The three detectors now run in the serving path on the absolute residual of the Ridge model frozen on 2019–2023. For the commodity and mandi being checked, a separate walk teaches that price guess again when any detector alarms and at least 30 days have passed, using the latest 365 labeled days. "
    "The gate then returns normal, caution, or abstain from errors and alarms already observed. The existing five-fold purged cross-validation of LightGBM on 2019–2024, with 2025 held out, is a training-time diagnostic. It is not this daily loop. Live schedulers refresh observations. They do not by themselves retrain on a residual alarm."
)

h1("Proposed Drift-Aware Framework")
p("Figure 1 shows the pipeline. Let ŷ_{t+1|t} be the next-day modal-price forecast issued at the end of day t, and let e_{t+1} = y_{t+1} − ŷ_{t+1|t} be its error, known only when y_{t+1} arrives. Every quantity below uses information available at the time it is computed.")
h2("Market Regime Change Detection")
p("The monitored stream is x_t = |e_t| of the deployed model. A reference mean μ_0 and deviation σ_0 are estimated on a calibration window: the first 180 days of the 2024 validation year. The one-sided Page–Hinkley statistic is")
eq("g_t = max{0, g_{t−1} + (x_t − μ_0)/σ_0 − δ},    alarm if g_t > λ.")
p("The rolling-threshold baseline alarms when the 30-day mean exceeds μ_0 + c σ_0/√30. The ADWIN-style test splits a bounded window (at most 300 samples, cuts every 5 samples, at least 20 samples per side) and signals a change when")
eq("|μ̂_1 − μ̂_0| > √(2 σ̂² m^{−1} ln(2/δ′)) + (2/3) m^{−1} ln(2/δ′),")
p(
    f"with m = (1/n_0 + 1/n_1)^{{−1}} and δ′ = δ/ln n. Inputs are clipped at six reference means and scaled to [0, 1] so the bound stays in the same units. "
    f"This is a simplified variant, not the exact exponential-histogram algorithm of {C('bifet2007')}. After an alarm, μ_0 and σ_0 are re-estimated on the next 30 observations."
)
p(
    "Detector constants (δ, λ, c) are to be chosen on the 2024 calibration window only, among settings with a cap on false alarms, minimizing delay. They are not to be tuned on 2025 outcomes. "
    "The run reported in Section 6 did not perform that selection. It used the protocol defaults δ = 0.5, λ = 50, ADWIN δ = 0.05, and c = 3."
)
h2("Drift-Triggered Model Adaptation")
p(
    f"The adaptive workhorse is the Ridge specification of {C('croplens2026')}: all 47 canonical features, median imputation, standard scaling, and Ridge with α = 1.0. "
    f"That choice is deliberate. Ridge won the frozen 2025 point-accuracy table in {C('croplens2026')}, and a linear refit is cheap enough that retraining cost can be reported honestly. "
    f"The production quantile model of {C('croplens2026')} remains LightGBM. This paper does not claim to replace it."
)
p("At an alarm time τ, provided at least κ = 30 days have passed since the last retraining, the Ridge parameters are refitted as")
eq("(w, b)_τ = arg min Σ_{s=τ−W}^{τ−1} (y_{s+1} − wᵀ x_s − b)² + α ||w||₂²,")
p("so the newest label used is y_τ, already observed (α = 1.0). The implementation refuses any training window whose newest label would postdate the decision time. Window length W ∈ {120, 240, 365} is selected on 2024 MAE only.")
p("Baselines, all chronological:")
ul([
    "*Fixed:* Ridge fitted on 2019–2023 only.",
    "*Rolling:* Ridge refitted every 30 days on the last W days, detector off.",
    "*Drift-triggered:* refit only when a detector fires and the cooldown κ has elapsed.",
])
p(
    "The project already contains a purged five-fold walk-forward of LightGBM on 2019–2024. That is a training-time cross-validation diagnostic, not a baseline of this paper. "
    "Equation (3) and the rolling baseline are the policies scored in Section 6. The serving path refits the requested series when any of the three detectors alarms and at least 30 days have passed, using the 2024-chosen window W = 365."
)
h2("Forecast Reliability Gate")
p("Let ē_ref be the mean absolute error on the 180-day calibration window. The error ratio and the drift count are")
eq("ρ_t = (1 / (30 ē_ref)) Σ_{k=0}^{29} |e_{t−k}|,    d_t = number of alarms in (t−60, t].")
p(
    "The gate outputs abstain if ρ_t ≥ τ_a, or if d_t ≥ 2 and ρ_t ≥ τ_c. It outputs caution when it is not abstaining and (ρ_t ≥ τ_c or d_t ≥ 1). Otherwise it outputs normal. "
    "Two alarms within 60 days stand in for persistence. Thresholds (τ_c, τ_a) are chosen on 2024 only, by F1 subject to a cap on the withheld share and on the flagged share. "
    "The gate makes no claim that a forecast is right or wrong. For evaluation only, a high-error label"
)
eq("H_t = 1{ (1/7) Σ_{k=1}^{7} |e_{t+k}| > 1.5 ē_ref }")
p(
    "uses future errors and must never enter a decision. That label is also the onset used to score detection delay in Section 6. "
    "The serving path emits normal, caution, or abstain for the requested series from errors and alarms already observed."
)
runin(
    "Algorithm 1 (chronological detect–adapt–gate loop).",
    " (1) Fit (w, b) on 2019–2023, and set μ_0, σ_0, and ē_ref from the first 180 days of 2024. "
    "(2) For each later day t, issue ŷ_{t+1|t}; when y_{t+1} arrives, form e_{t+1}. "
    "(3) Feed |e_{t+1}| to the monitor and record an alarm if it fires. "
    "(4) If there is an alarm and at least κ days have passed since the last refit, refit on the window whose newest label is y_{t+1} and reset the cooldown. "
    "(5) Compute ρ and d from errors and alarms known at that time, and emit normal, caution, or abstain for the next forecast. "
    "Section 6 executes steps (1)–(5) on the seed-42 rebuild. The serving path executes the same steps for the requested commodity and mandi, and a refit is triggered when any of the three detectors alarms.",
)

h1("Experimental Protocol and Metrics")
p("All metrics below were defined before scoring. Section 6 fills every reported cell from the seed-42 walk-forward. None of those numbers is filled from assumption.")
runin(
    "Controlled detector check (optional appendix).",
    " A synthetic absolute-error stream with known change times may be used only to sanity-check detector code: abrupt and gradual scale changes, a short reverting burst, and change-free streams. Those streams are not Agmarknet series and are not reported as mandi results.",
)
runin(
    "Walk-forward on the CropLens panel (primary).",
    " Policies run day by day from the end of training. The quantities recorded for the 19,240-row 2025 test set, in Rs./quintal unless noted, are point accuracy (MAE, RMSE, and MAPE) of the fixed, rolling, and drift-triggered policies; MAE in the 60 days after an alarm, counted on the series that alarmed; and the number of 2025 retrains. Recovery time, a paired per-series significance test, and wall-clock time were part of the original protocol and were not recorded in this run, so they are not given numeric values.",
)
runin(
    "Gate metrics.",
    " Flagged share, withheld share, precision, recall, and MAE of forecasts that pass, all against H_t. An error-only ablation and a drift-only ablation are reported so that RQ3 is not credited to a detector that adds no discrimination.",
)
runin(
    "Leakage safeguards.",
    " Detectors see only realised errors. Refits use labels up to the current day. H_t is computed after the fact. No parameter is tuned on 2025 outcomes. The only 2025 quantities are the reported metrics.",
)
runin(
    "What is not claimed.",
    " Detection of statistical drift is not identification of cause. An alarm on real mandi residuals may reflect a supply shock, a policy change, a data-quality problem, or a sensor change. Isolation Forest accuracy is not restated as a result of this paper. CQR coverage from [1] is not treated as a property of the gate.",
)

h1("Results")
p(
    "The frozen feature table was not in the workspace, so the raw panel was rebuilt with the project generator at seed 42 and passed through the canonical cleaner and 47-feature pipeline. "
    "The walk-forward is stored with the project evaluation outputs. It matches Table 1 exactly: 135,404 labeled rows, 96,766 in 2019–2023, 19,398 in 2024, and 19,240 in 2025, across 53 active commodity–mandi series. "
    "The first 180 days of 2024 contribute 9,540 calibration residuals, 180 in every series, with a pooled mean absolute error of Rs. 63.77/quintal. That is the reference the detectors use. "
    "On the same rebuild the fixed 2019–2023 Ridge model has 2025 MAE Rs. 68.14/quintal, RMSE Rs. 137.00/quintal, and MAPE 1.32%. "
    "The published frozen-snapshot scores, MAE Rs. 56.58/quintal, RMSE Rs. 113.60/quintal, and MAPE 1.11%, stay the reference for [1] and are not replaced."
)
h2("Change Detection (RQ1)")
p(
    "Table 2 scores the three detectors on the 2025 absolute residuals of the fixed Ridge model. The positive event is the evaluation-only label H_t: the first day of a seven-day run whose mean absolute residual exceeds 1.5 times that series' calibration mean. "
    "A new onset is suppressed for 60 days. The 2025 stream contains 222 such onsets. An alarm on the onset day or during the next 60 days counts as a detection. An undetected onset contributes 60 days, the match horizon, to the median delay. "
    "The 2020–2023 disruption windows end before monitoring starts on 29 June 2024 and are not used as labels. Page–Hinkley raises no alarm, so its precision on a stream that does contain onsets is 0.000 and its false-alarm rate is 0.000. It detects none of the 222 onsets. "
    "The simplified ADWIN test detects one onset, the single alarm in Table 3, so its precision is 1.000, its recall is 0.005, and its false-alarm rate is 0.000. "
    "The rolling threshold detects 35 of 222 onsets (recall 0.158) at precision 0.921, with three alarms outside every onset window (0.057 false alarms per series-year). "
    "Every median delay is 60 days because each detector catches fewer than half of the onsets, so the censored value is the median."
)
table(
    "Detection on the fixed Ridge residual stream, 2025. An onset is a seven-day mean absolute residual above 1.5 times the series calibration mean, coalesced at 60 days (222 onsets). Delay is in days and is censored at 60 when the onset is missed. FAR is false alarms per series-year.",
    ["Detector", "Recall", "Med. delay", "Prec.", "FAR / yr"],
    [
        ["Page–Hinkley", "0.000", "60", "0.000", "0.000"],
        ["ADWIN (simplified)", "0.005", "60", "1.000", "0.000"],
        ["Rolling threshold", "0.158", "60", "0.921", "0.057"],
    ],
    [2200, 1172, 1172, 1172, 1173],
)
p(
    "Table 3 records how often each untuned detector fired on the 2025 absolute residuals of the fixed Ridge model, relative to the Rs. 63.77/quintal calibration reference. "
    "Page–Hinkley, at λ = 50, is silent on all 53 series. The simplified ADWIN test fires once, on Onion at Azadpur on 18 October 2025. "
    "The 30-day threshold fires 38 times across 27 series (0.717 alarms per series-year). Potato at Mathura is the busiest series under that threshold, with four alarms, the first on 28 February 2025. "
    "An alarm here is a change in absolute forecast error on the rebuilt panel. It is not a supply-shock label."
)
table(
    "Measured RQ1 alarm counts on the seed-42 rebuild, 2025 only (53 series; defaults δ = 0.5, λ = 50, ADWIN δ = 0.05, c = 3).",
    ["Detector", "Alarms", "Series", "Alarms / yr"],
    [
        ["Page–Hinkley", "0", "0", "0.000"],
        ["ADWIN (simplified)", "1", "1", "0.019"],
        ["Rolling threshold", "38", "27", "0.717"],
    ],
    [2500, 1463, 1463, 1463],
)
h2("Fixed versus Adaptive Forecasting (RQ2)")
p(
    "Table 4 is the 2025 score of the frozen Ridge, the 30-day rolling refit, and the three drift-triggered policies. Window length was chosen from the rolling policy's 2024 MAE only: "
    "Rs. 172.79/quintal at 120 days, Rs. 106.61 at 240 days, and Rs. 82.02 at 365 days, so every adaptive policy uses W = 365. "
    "A rolling refit that matches or beats the drift trigger on MAE is an admissible outcome. The drift trigger's intended advantage is fewer retrains, not an automatic accuracy win. "
    "On this rebuild the frozen model has the lowest 2025 MAE, Rs. 68.14/quintal (RMSE Rs. 137.00). Page–Hinkley never alarms, so its triggered policy never refits and repeats that score. "
    "The one ADWIN refit, on the alarm of 18 October 2025, moves MAE to Rs. 68.29 and RMSE to Rs. 137.11. The threshold trigger refits 79 times in 2025 and reaches MAE Rs. 83.52 (RMSE Rs. 173.60). "
    "The rolling policy refits 634 times and reaches MAE Rs. 87.63 (RMSE Rs. 178.85). In the 60 days after an alarm, counted only on the series that alarmed, the ADWIN policy has MAE Rs. 67.31/quintal (60 days, one series) and the threshold policy has MAE Rs. 94.66/quintal over 4,404 series-days. "
    "Page–Hinkley never alarms and the rolling policy has its detector off, so those post-alarm cells repeat the policy MAE. "
    "The published frozen-snapshot scores, MAE Rs. 56.58/quintal, RMSE Rs. 113.60/quintal, and MAPE 1.11%, describe the original snapshot. They are a different price path from this rebuild."
)
table(
    "Adaptive policies on the 2025 test year of the seed-42 rebuild. W = 365 minimises 2024 rolling MAE. MAE, RMSE, and post-60 MAE are in Rs./quintal. Retrains count 2025 refits across 53 series. An asterisk means the 2025 post-alarm set is empty, so the cell repeats that policy's 2025 MAE.",
    ["Policy", "MAE", "RMSE", "Retrains", "Post-60"],
    [
        ["Fixed Ridge", "68.14", "137.00", "0", "68.14*"],
        ["Rolling, every 30 d", "87.63", "178.85", "634", "87.63*"],
        ["PH trigger", "68.14", "137.00", "0", "68.14*"],
        ["ADWIN trigger", "68.29", "137.11", "1", "67.31"],
        ["Threshold trigger", "83.52", "173.60", "79", "94.66"],
    ],
    [2100, 1197, 1197, 1197, 1198],
)
h2("Reliability Gate (RQ3)")
p(
    "Table 5 scores the gate on the Page–Hinkley-adapted forecasts. Thresholds were chosen on days after 28 June 2024 through the end of 2024, by F1 of abstention against H_t, subject to a withheld share of at most 20% and a flagged share of at most 40%. "
    "The selected pair is τ_c = 1.25 and τ_a = 1.5. On that 2024 slice the gate flags 17.71% of scored days and withholds 2.52%. "
    "The 2025 rows in the table are the 18,869 days that have 30 past residuals and seven future residuals. Issuing every forecast gives MAE Rs. 68.02/quintal on those days. "
    "Because that rule never abstains, its precision and recall against H_t are 0.000. The error-only ablation flags 18.77%, withholds 3.11%, and lowers the MAE of issued forecasts to Rs. 66.02, at precision 0.256 and recall 0.062. "
    "The 2025 withhold rate, 3.11%, stays near the 2.52% rate on the 2024 selection slice. Page–Hinkley raises no alarm, so the drift count d_t is zero throughout, the drift-only ablation repeats the no-gate row, and the full gate repeats the error-only row. "
    "The residual-ratio rule carries the whole gate on this rebuild."
)
table(
    "Reliability gate on Page–Hinkley-adapted 2025 forecasts (18,869 scored days). Thresholds τ_c = 1.25 and τ_a = 1.5 were fixed on post-calibration 2024. MAE of forecasts that pass is in Rs./quintal. A gate that never abstains has precision and recall 0.000 against H_t.",
    ["Gate", "Flag %", "Withhold %", "Prec.", "Rec.", "MAE pass"],
    [
        ["No gate", "0.00", "0.00", "0.000", "0.000", "68.02"],
        ["Error-only", "18.77", "3.11", "0.256", "0.062", "66.02"],
        ["Drift-only", "0.00", "0.00", "0.000", "0.000", "68.02"],
        ["Full gate", "18.77", "3.11", "0.256", "0.062", "66.02"],
    ],
    [1500, 1078, 1178, 1044, 1044, 1045],
)

h1("Discussion")
p(
    "The populated cells answer the three questions on this rebuild. Page–Hinkley, at the untuned λ = 50, identifies none of the 222 high-error onsets. The simplified ADWIN test identifies one. "
    "The rolling threshold identifies 35, at a false-alarm rate of 0.057 per series-year, and still leaves the median delay at the 60-day censoring cap. "
    "Drift-triggered retraining does not improve 2025 point error over the frozen Ridge: the silent Page–Hinkley policy stays at MAE Rs. 68.14/quintal, the single ADWIN refit moves it to Rs. 68.29, and the threshold policy, with 79 retrains, moves it to Rs. 83.52. "
    "The rolling refit is the most expensive and the least accurate of the five, at 634 retrains and MAE Rs. 87.63. "
    "The reliability gate withholds 3.11% of scored 2025 forecasts and reduces MAE on the forecasts it issues from Rs. 68.02 to Rs. 66.02, while recalling only 0.062 of the high-error labels. "
    "Because Page–Hinkley is silent, that reduction is entirely the error-ratio rule."
)
runin(
    "Separation from [1].",
    " Point-forecast ranking, CQR coverage, SHAP, Granger tests, leave-one-mandi-out MAE, and qualitative Isolation Forest case studies remain results of [1]. Repeating them here would duplicate that paper. "
    "This manuscript exists because those results do not answer RQ1–RQ3. The alarm counts in Table 3 are new, and they belong to the seed-42 rebuild rather than to the frozen snapshot whose Ridge MAE is Rs. 56.58/quintal.",
)
runin(
    "Likely failure modes.",
    " A short error burst can trip Page–Hinkley without a lasting regime change. On this rebuild the opposite occurred: λ = 50 produced no 2025 alarm, while the rolling threshold produced 38. "
    "A volatility increase raises irreducible error, so ρ_t against a fixed ē_ref can stay in abstain even when refitting cannot help. Detectors that watch |e_t| are blind to shifts that leave residual magnitude unchanged. "
    "The 180-day calibration window is assumed change-free. That was a modelling choice, not a fact about 2024 mandis.",
)
runin(
    "Operational reading of the three outputs.",
    " A normal status leaves the price guess unchanged. A caution status can be shown with a notice that recent error exceeds the calibration level. An abstention holds the price guess back. "
    "Thresholds fixed once on 2024 may not carry over to a later regime, so the reference should be reviewed after any confirmed change. A simple rolling refit is the default against which any drift-triggered scheme must be compared. "
    "The serving path reports the three detector statuses, teaches the requested series again when any detector alarms and the 30-day cooldown has elapsed, and holds the price guess back when the gate abstains.",
)
runin(
    "Cost.",
    " Ridge refits on 47 features are cheap enough that the rolling policy can refit 634 times in the 2025 slice. That cost did not buy accuracy on this rebuild. Wall-clock per series was not the recorded metric. The recorded cost is the retrain count in Table 4.",
)

h1("Limitations")
p(
    "The original draft specified the full detect–adapt–gate loop. Tables 2–5 now report that loop on a rebuild whose row contract matches [1]. "
    "The detection delay is censored at 60 days, and that censored value is the median for every detector. The rebuild's Ridge MAE (Rs. 68.14/quintal) is a different price path from the published MAE (Rs. 56.58/quintal)."
)
p(
    "The primary evaluation uses a one-day horizon and the Ridge point model. It leaves CQR on its original calibration, leaves LightGBM untouched, and produces no supervised shock labels. The four 2020–2023 windows remain qualitative checks."
)
p(
    f"These results are confined to ten commodities and ten mandis on the seed-42 rebuild of the snapshot studied in {C('croplens2026')}. Transfer to other markets, or to multi-step advisory horizons, is a separate measurement."
)

h1("Conclusion and Future Work")
p(
    f"This paper specified a chronological detect–adapt–gate layer for APMC mandi price forecasting, on top of the CropLens AI panel and Ridge baseline of {C('croplens2026')}, without repeating that paper's eight-model leaderboard. "
    "One walk-forward on the seed-42 rebuild scores all three questions. On 53 series in 2025, Page–Hinkley raises 0 alarms, the simplified ADWIN test raises 1, and the rolling threshold raises 38. "
    "Against 222 evaluation-only high-error onsets, the corresponding recalls are 0.000, 0.005, and 0.158, and every median delay sits at the 60-day censoring cap. "
    "The frozen Ridge MAE of Rs. 68.14/quintal remains the lowest of the five policies. The gate withholds 3.11% of scored forecasts and recalls 0.062 of the high-error labels. With Page–Hinkley silent, the drift count adds nothing to that gate."
)
p(
    f"Next work is to repeat the same protocol on the original frozen table; to choose (δ, λ, c) on 2024 under a false-alarm cap, which this run deliberately left at the protocol defaults; "
    f"to require persistence before alarming if burst false alarms dominate; and to test a re-baselined ē_ref after confirmed volatility shifts. "
    f"Online conformal updates {C('gibbs2021')} and LightGBM-triggered adaptation remain later extensions."
)

BLOCKS.append(("ack",
    "The authors thank the maintainers of the Agmarknet/data.gov.in open data portal and the NASA POWER project for the public data feeds the CropLens AI study [1] relies on."
))
BLOCKS.append(("disclosure",
    "The authors have no competing interests to declare that are relevant to the content of this article."
))

refs([
    "Aggrawal, S., Tomar, M., Jha, K.K., Raghav, H., Parashar, D., Sachan, L.: CropLens AI: APMC market intelligence, supply shock detection and procurement intelligence platform. Unpublished manuscript, ABES Engineering College, Ghaziabad (2026)",
    "Page, E.S.: Continuous inspection schemes. Biometrika {b}41{/b}(1/2), 100–115 (1954)",
    "Bifet, A., Gavaldà, R.: Learning from time-changing data with adaptive windowing. In: Proceedings of the SIAM International Conference on Data Mining, pp. 443–448. SIAM (2007)",
    "Gama, J., Medas, P., Castillo, G., Rodrigues, P.: Learning with drift detection. In: Bazzan, A.L.C., Labidi, S. (eds.) Advances in Artificial Intelligence – SBIA 2004. LNCS, vol. 3171, pp. 286–295. Springer, Berlin, Heidelberg (2004)",
    "Gama, J., Žliobaitė, I., Bifet, A., Pechenizkiy, M., Bouchachia, A.: A survey on concept drift adaptation. ACM Computing Surveys {b}46{/b}(4), 44:1–44:37 (2014)",
    "Lu, J., Liu, A., Dong, F., Gu, F., Gama, J., Zhang, G.: Learning under concept drift: A review. IEEE Transactions on Knowledge and Data Engineering {b}31{/b}(12), 2346–2363 (2019)",
    "Hamilton, J.D.: A new approach to the economic analysis of nonstationary time series and the business cycle. Econometrica {b}57{/b}(2), 357–384 (1989)",
    "Hoerl, A.E., Kennard, R.W.: Ridge regression: Biased estimation for nonorthogonal problems. Technometrics {b}12{/b}(1), 55–67 (1970)",
    "Romano, Y., Patterson, E., Candès, E.J.: Conformalized quantile regression. In: Advances in Neural Information Processing Systems, vol. 32, pp. 3543–3553 (2019)",
    "Gibbs, I., Candès, E.J.: Adaptive conformal inference under distribution shift. In: Advances in Neural Information Processing Systems, vol. 34 (2021)",
    "Geifman, Y., El-Yaniv, R.: Selective classification for deep neural networks. In: Advances in Neural Information Processing Systems, vol. 30 (2017)",
    "Purohit, A., Panigrahi, B.K., Sethy, H., Behera, B.: Time series forecasting of price of agricultural products using hybrid methods. Applied Artificial Intelligence {b}35{/b}(14), 1936–1967 (2021)",
    "Paul, R.K., et al.: Machine learning techniques for forecasting agricultural prices: A case of brinjal in Odisha, India. PLoS ONE {b}17{/b}(7), e0270553 (2022)",
    "Guo, H., Woodruff, A., Yadav, A.: Improving lives of indebted farmers using deep learning: Predicting agricultural produce prices using convolutional neural networks. In: Proceedings of the AAAI Conference on Artificial Intelligence, vol. 34, pp. 13253–13260 (2020)",
])


TOKEN = re.compile(r"\*([^*]+)\*|`([^`]+)`|\{b\}(.+?)\{/b\}")


def rich_runs(text: str, size: str | None = None) -> str:
    parts: list[str] = []
    pos = 0
    for match in TOKEN.finditer(text):
        if match.start() > pos:
            parts.append(run(text[pos:match.start()], size=size))
        if match.group(1) is not None:
            parts.append(run(match.group(1), italic=True, size=size))
        elif match.group(2) is not None:
            parts.append(run(match.group(2), code=True, size=size))
        else:
            parts.append(run(match.group(3), bold=True, size=size))
        pos = match.end()
    if pos < len(text):
        parts.append(run(text[pos:], size=size))
    return "".join(parts)


def run(text: str, *, italic: bool = False, bold: bool = False, code: bool = False, size: str | None = None, super_text: bool = False) -> str:
    props = []
    if code:
        props.append('<w:rStyle w:val="e-mail"/>')
    if bold:
        props.append("<w:b/><w:bCs/>")
    if italic:
        props.append("<w:i/><w:iCs/>")
    if size:
        props.append(f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>')
    if super_text:
        props.append('<w:vertAlign w:val="superscript"/>')
    rpr = f"<w:rPr>{''.join(props)}</w:rPr>" if props else ""
    return f"<w:r>{rpr}<w:t xml:space=\"preserve\">{escape(text)}</w:t></w:r>"


def paragraph(style: str | None, inner: str, extra: str = "") -> str:
    style_xml = f'<w:pStyle w:val="{style}"/>' if style else ""
    return f"<w:p><w:pPr>{style_xml}{extra}</w:pPr>{inner}</w:p>"


def seq_field(kind: str, cached: int, bold: bool = False) -> str:
    b = "<w:b/>" if bold else ""
    rpr = f"<w:rPr>{b}</w:rPr>" if b else ""
    no_proof = f"<w:rPr>{b}<w:noProof/></w:rPr>"
    instr = " SEQ \"Table\" \\* MERGEFORMAT " if kind == "Table" else " SEQ \"Equation\" \\n \\* MERGEFORMAT " if kind == "Equation" else " SEQ \"Figure\" \\* MERGEFORMAT "
    return (
        f"<w:r>{rpr}<w:fldChar w:fldCharType=\"begin\"/></w:r>"
        f"<w:r>{rpr}<w:instrText xml:space=\"preserve\">{instr}</w:instrText></w:r>"
        f"<w:r>{rpr}<w:fldChar w:fldCharType=\"separate\"/></w:r>"
        f"<w:r>{no_proof}<w:t>{cached}</w:t></w:r>"
        f"<w:r>{rpr}<w:fldChar w:fldCharType=\"end\"/></w:r>"
    )


def cell_xml(text: str, width: int, *, header: bool, last: bool, center: bool) -> str:
    borders = []
    if header:
        borders.append('<w:top w:val="single" w:sz="12" w:space="0" w:color="000000"/>')
        borders.append('<w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/>')
    elif last:
        borders.append('<w:bottom w:val="single" w:sz="12" w:space="0" w:color="000000"/>')
    border_xml = f"<w:tcBorders>{''.join(borders)}</w:tcBorders>" if borders else ""
    align = "center" if center else "left"
    starred = text.endswith("*")
    body = text[:-1] if starred else text
    content = run(body, bold=header, size="18")
    if starred:
        content += run("*", size="18", super_text=True)
    return (
        "<w:tc>"
        f"<w:tcPr><w:tcW w:w=\"{width}\" w:type=\"dxa\"/>{border_xml}<w:vAlign w:val=\"center\"/></w:tcPr>"
        f"<w:p><w:pPr><w:ind w:firstLine=\"0\"/><w:jc w:val=\"{align}\"/>"
        "<w:spacing w:before=\"40\" w:after=\"40\"/>"
        "<w:rPr><w:sz w:val=\"18\"/><w:szCs w:val=\"18\"/></w:rPr></w:pPr>"
        f"{content}</w:p></w:tc>"
    )


def table_xml(caption: str, headers: list[str], rows: list[list[str]], widths: list[int], number: int) -> str:
    if sum(widths) != TABLE_WIDTH:
        raise ValueError(f"Column widths sum to {sum(widths)} for table {number}")
    grid = "".join(f'<w:gridCol w:w="{width}"/>' for width in widths)
    def row_xml(values: list[str], header: bool, last: bool) -> str:
        cells = "".join(
            cell_xml(value, widths[index], header=header, last=last, center=index > 0)
            for index, value in enumerate(values)
        )
        return f"<w:tr><w:trPr><w:jc w:val=\"center\"/></w:trPr>{cells}</w:tr>"
    body = row_xml(headers, True, False) + "".join(
        row_xml(values, False, index == len(rows) - 1) for index, values in enumerate(rows)
    )
    # The Table Caption button centers a one-line caption and justifies a caption that wraps.
    align = "both" if len(caption) > 80 else "center"
    caption_xml = paragraph(
        "tablecaption",
        run("Table ", bold=True) + seq_field("Table", number, bold=True) + run(". ", bold=True) + rich_runs(caption),
        f'<w:jc w:val="{align}"/>',
    )
    return (
        caption_xml
        + "<w:tbl><w:tblPr>"
        f"<w:tblW w:w=\"{TABLE_WIDTH}\" w:type=\"dxa\"/><w:jc w:val=\"center\"/><w:tblLayout w:type=\"fixed\"/>"
        "<w:tblCellMar><w:left w:w=\"70\" w:type=\"dxa\"/><w:right w:w=\"70\" w:type=\"dxa\"/></w:tblCellMar>"
        "<w:tblLook w:val=\"0000\" w:firstRow=\"0\" w:lastRow=\"0\" w:firstColumn=\"0\" w:lastColumn=\"0\" w:noHBand=\"0\" w:noVBand=\"0\"/>"
        f"</w:tblPr><w:tblGrid>{grid}</w:tblGrid>{body}</w:tbl>"
    )


def figure_xml(body: str, caption: str, number: int) -> str:
    box = (
        "<w:tbl><w:tblPr>"
        f"<w:tblW w:w=\"{TABLE_WIDTH}\" w:type=\"dxa\"/><w:jc w:val=\"center\"/><w:tblLayout w:type=\"fixed\"/>"
        "<w:tblBorders>"
        '<w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:left w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:right w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        "</w:tblBorders></w:tblPr>"
        f"<w:tblGrid><w:gridCol w:w=\"{TABLE_WIDTH}\"/></w:tblGrid>"
        "<w:tr><w:tc><w:tcPr>"
        f"<w:tcW w:w=\"{TABLE_WIDTH}\" w:type=\"dxa\"/><w:tcMar>"
        '<w:top w:w="80" w:type="dxa"/><w:left w:w="120" w:type="dxa"/>'
        '<w:bottom w:w="80" w:type="dxa"/><w:right w:w="120" w:type="dxa"/>'
        "</w:tcMar></w:tcPr>"
        f"<w:p><w:pPr><w:pStyle w:val=\"p1a\"/></w:pPr>{rich_runs(body)}</w:p>"
        "</w:tc></w:tr></w:tbl>"
    )
    align = "both" if len(caption) > 80 else "center"
    caption_xml = paragraph(
        "figurecaption",
        run("Fig. ", bold=True) + seq_field("Figure", number, bold=True) + run(". ", bold=True) + rich_runs(caption),
        f'<w:jc w:val="{align}"/>',
    )
    return box + caption_xml


def equation_xml(text: str, number: int) -> str:
    inner = (
        '<w:r><w:tab/></w:r>'
        + run(text, italic=True)
        + '<w:r><w:tab/><w:t>(</w:t></w:r>'
        + seq_field("Equation", number)
        + "<w:r><w:t>)</w:t></w:r>"
    )
    return paragraph("equation", inner)


def emit_body() -> str:
    chunks: list[str] = []
    table_no = 0
    fig_no = 0
    eq_no = 0
    previous = "head"
    chunks.append(paragraph("papertitle", run(
        "CropLens AI: APMC Market Intelligence, Supply Shock Detection and Procurement Intelligence Platform"
    )))
    chunks.append(paragraph("author", run(
        "Sahil Aggrawal, Manuraj Tomar, Krishan Kant Jha, Hemant Raghav, Divya Parashar, and Lokendra Sachan"
    )))
    emails = (
        "sahilaggrawal@gmail.com, manurajtomar@gmail.com, krishankant4019@gmail.com, "
        "hr24740@gmail.com, parashardivy@gmail.com, lokendrasachan20@gmail.com"
    )
    chunks.append(paragraph(
        "address",
        run("ABES Engineering College, Ghaziabad, India")
        + "<w:r><w:br/></w:r>"
        + run(emails, code=True),
    ))
    chunks.append(paragraph(
        "abstract",
        run("Abstract. ", bold=True) + run(ABSTRACT),
        '<w:spacing w:after="0"/><w:ind w:firstLine="0"/>',
    ))
    chunks.append(paragraph(
        "keywords",
        run("Keywords:", bold=True) + run(
            " APMC mandi, concept drift, change detection, adaptive forecasting, forecast reliability, selective prediction, Agmarknet, India."
        ),
    ))
    for block in BLOCKS:
        kind = block[0]
        if kind == "h1":
            chunks.append(paragraph("heading1", run(block[1])))
            previous = "head"
        elif kind == "h2":
            chunks.append(paragraph("heading2", run(block[1])))
            previous = "head"
        elif kind == "p":
            style = "p1a" if previous in {"head", "table", "fig", "eq", "ul"} else None
            chunks.append(paragraph(style, rich_runs(block[1])))
            previous = "p"
        elif kind == "ul":
            items = block[1]
            for index, item in enumerate(items):
                if len(items) == 1:
                    spacing = ""
                elif index == 0:
                    spacing = '<w:spacing w:before="160" w:after="0"/>'
                elif index == len(items) - 1:
                    spacing = '<w:spacing w:before="0" w:after="160"/>'
                else:
                    spacing = '<w:spacing w:before="0" w:after="0"/>'
                chunks.append(paragraph("bulletitem", rich_runs(item), spacing))
            previous = "ul"
        elif kind == "runin":
            lead, rest = block[1], block[2]
            body = rest[1:] if rest.startswith(" ") else rest
            chunks.append(paragraph(
                "p1a",
                '<w:r><w:rPr><w:rStyle w:val="heading3"/></w:rPr>'
                f'<w:t xml:space="preserve">{escape(lead)} </w:t></w:r>'
                + rich_runs(body),
                '<w:spacing w:before="200"/><w:ind w:firstLine="0"/>',
            ))
            previous = "p"
        elif kind == "eq":
            eq_no += 1
            chunks.append(equation_xml(block[1], eq_no))
            previous = "eq"
        elif kind == "table":
            table_no += 1
            _, caption, headers, rows, widths = block
            chunks.append(table_xml(caption, headers, rows, widths, table_no))
            previous = "table"
        elif kind == "fig":
            fig_no += 1
            chunks.append(figure_xml(block[1], block[2], fig_no))
            previous = "fig"
        elif kind == "ack":
            chunks.append(paragraph(
                "acknowlegments",
                '<w:r><w:rPr><w:rStyle w:val="heading3"/></w:rPr><w:t>Acknowledgments.</w:t></w:r>'
                + run(" " + block[1]),
            ))
            previous = "p"
        elif kind == "disclosure":
            chunks.append(paragraph(
                "acknowlegments",
                '<w:r><w:rPr><w:rStyle w:val="heading3"/></w:rPr><w:t>Disclosure of Interests.</w:t></w:r>'
                + run(" " + block[1]),
            ))
            previous = "p"
        elif kind == "refs":
            chunks.append(paragraph(
                "heading1",
                run("References"),
                '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="0"/></w:numPr><w:ind w:left="567" w:hanging="567"/>',
            ))
            # Fourteen entries need a two-digit hanging indent. The Reference Item
            # button widens the indent from the single-digit default.
            for item in block[1]:
                chunks.append(paragraph(
                    "referenceitem",
                    rich_runs(item),
                    '<w:ind w:left="510" w:hanging="397"/>',
                ))
            previous = "p"
        else:
            raise ValueError(kind)
    return "".join(chunks), table_no, fig_no, eq_no


def transform_xml(name: str, data: str) -> str:
    if name == "word/document.xml":
        body, tables, figures, equations = emit_body()
        print(f"abstract words: {len(ABSTRACT.split())}")
        print(f"tables {tables}, figures {figures}, equations {equations}")
        start = data.find("<w:body>") + len("<w:body>")
        end = data.rfind("<w:sectPr")
        return data[:start] + body + data[end:]
    if name == "word/header1.xml":
        return data.replace("F. Author and S. Author", "S. Aggrawal et al.")
    if name == "word/header2.xml":
        return data.replace("Contribution Title (shortened if too long)", "CropLens AI: Drift, Adaptation, and Reliability")
    if name == "word/_rels/document.xml.rels":
        data = re.sub(r'\s*<Relationship Id="rId1"[^>]*/>', "", data)
        data = re.sub(r'\s*<Relationship Id="rId9"[^>]*/>', "", data)
        data = re.sub(r'\s*<Relationship Id="rId10"[^>]*/>', "", data)
        return data
    if name == "[Content_Types].xml":
        data = data.replace('<Default Extension="bin" ContentType="application/vnd.ms-office.vbaProject"/>', "")
        data = data.replace(
            'application/vnd.ms-word.document.macroEnabled.main+xml',
            'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml',
        )
        data = re.sub(r'\s*<Override PartName="/word/vbaData.xml"[^>]*/>', "", data)
        data = re.sub(r'\s*<Override PartName="/word/charts/chart1.xml"[^>]*/>', "", data)
        return data
    if name == "_rels/.rels":
        return re.sub(r'<Relationship Id="R2f9a12ed56c04698"[^>]*/>', "", data)
    if name == "docProps/core.xml":
        title = "CropLens AI: APMC Market Intelligence, Supply Shock Detection and Procurement Intelligence Platform"
        data = data.replace("<dc:creator></dc:creator>", "<dc:creator>Sahil Aggrawal</dc:creator>")
        data = data.replace("<dc:creator/>", "<dc:creator>Sahil Aggrawal</dc:creator>")
        data = data.replace("<dc:description>Styles and macros for Springer Lecture Notes</dc:description>", f"<dc:title>{title}</dc:title><dc:description>Springer proceedings manuscript</dc:description>")
        data = data.replace("2023-10-25T07:01:00Z", "2026-12-08T13:00:00Z")
        return data
    if name == "word/settings.xml" and "updateFields" not in data:
        return data.replace("</w:settings>", '<w:updateFields w:val="true"/></w:settings>')
    return data


def build() -> None:
    skip_prefixes = ("word/vba", "customUI/", "word/charts/")
    with zipfile.ZipFile(TEMPLATE) as source:
        payload = {}
        for info in source.infolist():
            if info.filename.startswith(skip_prefixes) or info.filename.endswith("/"):
                continue
            raw = source.read(info.filename)
            if info.filename.endswith(".xml") or info.filename.endswith(".rels"):
                text = raw.decode("utf-8")
                text = transform_xml(info.filename, text)
                payload[info.filename] = text.encode("utf-8")
            else:
                payload[info.filename] = raw
    for output in OUTPUTS:
        output.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as target:
            for name, blob in payload.items():
                target.writestr(name, blob)
        print(output, output.stat().st_size)


if __name__ == "__main__":
    build()
