"""Put the ICDSI 2027 CropLens paper into the Springer proceedings template."""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_springer_docx as B

TEMPLATE = Path(r"C:\Users\DELL\Downloads\splnproc2510.docm")
OUT_DIR = Path(r"d:\e disk\CropLens\CropLens_AI\reports\research_paper")
FIG_DIR = OUT_DIR / "icdsi_figures"
DOCX = OUT_DIR / "Aggarwal_CropLensAI_ICDSI.docx"
DOCX_DL = Path(r"C:\Users\DELL\Downloads\Aggarwal_CropLensAI_ICDSI.docx")

ABSTRACT = (
    "Farmers selling produce in India's Agricultural Produce Market Committee (APMC) mandis routinely make "
    "sell-or-hold decisions with almost no forward visibility into how prices will move over the following days, "
    "which contributes to distress selling during harvest gluts. This paper evaluates CropLens AI, a pipeline that "
    "fuses daily Agmarknet wholesale price records with NASA POWER meteorological indices and Sentinel-2 derived "
    "vegetation indices into a canonical table of 47 engineered features spanning ten commodities and ten mandis "
    "between January 2019 and December 2025 (135,404 daily rows). We benchmark eight forecasting approaches – "
    "naive persistence, Ridge regression, three gradient-boosted tree variants, and three deep sequence models "
    "(LSTM, GRU, and a Temporal Fusion Transformer) – on an identical, strictly out-of-sample 2025 test partition "
    "(19,240 rows). Ridge regression achieves the lowest point-forecast error (MAE = Rs. 56.58/quintal, an 18.44% "
    "improvement over the naive baseline), a result traced to the near-martingale character of daily mandi prices "
    "(day-to-day correlation above 0.97 for every commodity, alongside Augmented Dickey–Fuller evidence of "
    "non-stationarity in all ten series). Because point accuracy alone is not decision-useful for procurement "
    "planning, LightGBM quantile regression is additionally calibrated with Mondrian group-conditional "
    "conformalized quantile regression (CQR), lifting empirical 80% interval coverage from an uncalibrated 76.69% "
    "to a calibrated 79.49% while eliminating all 652 raw quantile-crossing violations. Diebold–Mariano tests, "
    "SHAP attribution, Granger causality screening across 53 commodity-mandi groups, and leave-one-mandi-out "
    "validation substantiate these findings and explain why arrivals rank ahead of temperature and rainfall among "
    "exogenous drivers of next-day price. An operational anomaly layer is qualitatively cross-checked against four "
    "documented supply disruptions (2020–2023); signatures in arrivals, weather, and price dynamics align with "
    "external reports, but no labeled shock-classification accuracy is claimed."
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


def eq(text: str) -> None:
    BLOCKS.append(("eq", text))


def table(caption: str, headers: list[str], rows: list[list[str]], widths: list[int]) -> None:
    BLOCKS.append(("table", caption, headers, rows, widths))


def image(path: str, caption: str, cx: int, cy: int) -> None:
    BLOCKS.append(("image", path, caption, cx, cy))


def font(size: int) -> ImageFont.ImageFont:
    for name in ("arial.ttf", "calibri.ttf", "times.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def hbars(path: Path, pairs: list[tuple[str, float]], xlabel: str) -> None:
    pairs = sorted(pairs, key=lambda item: item[1], reverse=True)
    width, height = 1500, 860
    left, right, top, bottom = 250, 130, 50, 70
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    label_font = font(22)
    axis_font = font(20)
    max_value = max(value for _, value in pairs) * 1.08
    plot_w = width - left - right
    plot_h = height - top - bottom
    slot = plot_h / len(pairs)
    draw.line((left, top, left, height - bottom), fill="black", width=2)
    draw.line((left, height - bottom, width - right, height - bottom), fill="black", width=2)
    for pair_index, (label, value) in enumerate(pairs):
        y = top + pair_index * slot + slot * 0.22
        bar_h = slot * 0.52
        bar_w = plot_w * (value / max_value)
        draw.rectangle((left, y, left + bar_w, y + bar_h), fill="#1f4e79")
        draw.text((12, y), label, fill="black", font=label_font)
        draw.text((left + bar_w + 8, y), f"{value:,.2f}", fill="black", font=axis_font)
    draw.text((left, height - 36), xlabel, fill="black", font=axis_font)
    image.save(path)


def vbars(path: Path, labels: list[str], values: list[float], ylabel: str) -> None:
    width, height = 1500, 860
    left, right, top, bottom = 90, 30, 40, 180
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    label_font = font(20)
    axis_font = font(20)
    max_value = max(values) * 1.12
    plot_w = width - left - right
    plot_h = height - top - bottom
    slot = plot_w / len(values)
    baseline = top + plot_h
    draw.line((left, top, left, baseline), fill="black", width=2)
    draw.line((left, baseline, width - right, baseline), fill="black", width=2)
    for index, (label, value) in enumerate(zip(labels, values)):
        bar_h = plot_h * (value / max_value)
        x0 = left + index * slot + slot * 0.22
        x1 = x0 + slot * 0.56
        draw.rectangle((x0, baseline - bar_h, x1, baseline), fill="#1f4e79")
        value_text = f"{value:.2f}"
        draw.text((x0 - 4, baseline - bar_h - 28), value_text, fill="black", font=axis_font)
        text_image = Image.new("RGBA", (220, 36), (255, 255, 255, 0))
        ImageDraw.Draw(text_image).text((0, 0), label, fill="black", font=label_font)
        rotated = text_image.rotate(40, expand=True)
        image.paste(rotated, (int(x0) - 10, baseline + 8), rotated)
    draw.text((8, top), ylabel, fill="black", font=axis_font)
    image.save(path)


def make_figures() -> tuple[Path, Path]:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    shap = FIG_DIR / "fig1_shap.png"
    lomo = FIG_DIR / "fig2_lomo.png"
    hbars(
        shap,
        [
            ("price-lag-52w", 9.53),
            ("pct-rank", 11.43),
            ("reversal-signal", 14.26),
            ("price-velocity-7d", 31.69),
            ("price-lag-1w", 41.61),
            ("price-lag-3d", 60.67),
            ("price-ema-21d", 66.55),
            ("price-lag-2d", 432.15),
            ("price-ema-7d", 870.22),
            ("price-lag-1d", 1833.14),
        ],
        "Mean |SHAP value| (Rs/qtl)",
    )
    vbars(
        lomo,
        ["Khanna", "Karnal", "Farrukhabad", "Lasalgaon", "Agra", "Mathura", "Indore", "Kolkata", "Guntur", "Azadpur"],
        [15.14, 35.19, 40.03, 45.87, 47.76, 53.70, 110.16, 146.63, 152.45, 276.53],
        "MAE (Rs/qtl)",
    )
    return shap, lomo


h1("Introduction")
p(
    "About 85% of all farmers in India manage to run small or marginal farms, the majority of which sell produce in the "
    "APMC mandi where local traders set the price of the day through public auction. This price means nothing to the farmer "
    "arriving with a truckload of onions or tomatoes since they have no idea that this shipment may go for a higher price three "
    "days down the line or even in a mandi located 150 kilometers away. The lack of such detailed foreknowledge is what makes "
    "harvest seasons in Indian agriculture synonymous with price drops and subsequent spikes that hit farmers harder compared "
    "to traders who can wait for a better time to sell their goods."
)
p(
    "While at first glance we see an ordinary time-series forecasting issue here, it is worth noting that the behavior of daily modal "
    "prices is rather unique. Indeed, the day's price actually gives a strong indication of the next day's price. However, instead "
    "of trying to answer the question of whether the price is going to go up or down we need to know how wide the confidence "
    "interval is and whether a supply shock is occurring at the moment."
)
p(
    "CropLens AI pulls together three very different data sources: wholesale trade records from Agmarknet (accessed through the "
    "data.gov.in resource API), daily weather indices from NASA POWER, and NDVI vegetation scores derived from Sentinel-2 "
    "imagery. We reduce these to one feature table with no look-ahead leakage, and the same table is used for both training "
    "and inference. The paper makes five contributions."
)
ul([
    "*Feature pipeline.* We built a reproducible pipeline of 47 variables covering price dynamics, arrival dynamics, weather stress, NDVI momentum, calendar and festival effects, and distance-to-hub gradients across mandis. Every variable is computed the same way for ten commodities and ten mandis over a seven-year window.",
    "*Benchmark.* Eight families of forecasting models are compared on a single frozen test set, the chronologically held-out year 2025. A lower error could be a lucky occurrence; thus, we evaluate the differences using Diebold–Mariano tests.",
    "*Prediction bands.* Conformalized quantile regression allows us to obtain P10, P50, and P90 price bands for each botanical commodity group. We report the coverage of these bands with respect to the observed prices, as well as the price interval widths that these coverage levels imply.",
    "*Diagnostics.* ADF, Ljung–Box, and Granger causality tests help explain why the benchmark turns out the way it does, so the models are not treated as black boxes.",
    "*Spatial checks.* Leave-one-mandi-out (LOMO) validation and SHAP attribution test whether what the models learn carries over to mandis they have not seen.",
])
p(
    "Procurement routing and supply-shock alerts in the deployed CropLens stack reuse the same feature store. The primary empirical "
    "contribution here is the frozen 2025 forecasting and uncertainty benchmark, while shock cross-checks in Section 9.3 are "
    "qualitative triage only, not supervised shock-detection evaluation."
)

h1("Related Work")
p(
    "ARIMA in the Box–Jenkins tradition [1] has been the standard tool for commodity price analysis for a long time. "
    "Because it depends on stationarity, we run Augmented Dickey–Fuller tests [2] in Section 5 before making any modeling decision. "
    "Granger's framework [3] answers a different question: does an outside variable, such as rainfall or arrivals, actually contain "
    "information about future prices? We use it in Section 5.3."
)
p(
    "Indian wholesale price forecasting has increasingly used Agmarknet and data.gov.in modal-price series, often comparing "
    "statistical baselines with machine-learning and deep models on single-commodity or multi-market panels [18], [19], [20], [21], [22]. "
    "Those studies typically emphasize point-accuracy leaderboards. Few combine multimodal covariates, strict calendar holdouts, "
    "distribution-free interval calibration, and explicit near-martingale diagnostics on daily APMC modal prices. Our work situates "
    "CropLens AI in that line while reporting when a regularized linear baseline wins on aggregate MAE and when tree-based quantile "
    "models still add commodity-level and uncertainty value."
)
p(
    "Since XGBoost [4], gradient-boosted trees have been the go-to choice for tabular forecasting. LightGBM [5] (histogram-based) "
    "and CatBoost [6] (ordered boosting) compete with it directly, and we benchmark all three. Deep sequence models were proposed "
    "as alternatives because they can learn longer-range dependencies without hand-built lags. These include the LSTM [7], the "
    "simplified GRU gate [8], and attention-based models such as the Temporal Fusion Transformer [9]. Section 7 checks whether "
    "that extra capacity pays off on a series this persistent."
)
p(
    "A point forecast alone rarely guides a real decision. Quantile regression [10] estimates a conditional quantile directly, and "
    "Ridge's ℓ2 penalty [11] is a natural reaction to the heavy multicollinearity among short-horizon lag features (Section 4.2). "
    "Conformal prediction [12] and its conformalized quantile regression variant [13] provide distribution-free coverage guarantees "
    "on top of any base quantile model, so Section 8 calibrates with CQR, not the raw quantile outputs. For model comparison we use "
    "the Diebold–Mariano test [14] with a Newey–West HAC variance estimator [15]. The Ljung–Box statistic [16] diagnoses residual "
    "dependence, and SHAP [17] the interpretability."
)

h1("Data Sources and Study Design")
p(
    "CropLens AI's feature store draws on three public sources that are operated independently, and a scheduled ingestion service "
    "keeps them synchronized. From Agmarknet, via the data.gov.in resource API, we take daily modal prices and arrival quantities. "
    "The NASA POWER Daily Point API gives us temperature and rainfall at each mandi's coordinates. For crop condition, we use "
    "Sentinel-2 derived NDVI composites as a stand-in for the vegetative health of the standing crop. All three streams are joined "
    "on (commodity, mandi, date) into a table covering ten commodities (Chilli Red, Gram/Chana, Maize, Mustard, Onion, Paddy/Dhan, "
    "Potato, Soyabean, Tomato, Wheat) across ten mandis (Agra, Azadpur, Farrukhabad, Guntur, Indore, Karnal, Khanna, Kolkata, "
    "Lasalgaon, Mathura), giving 135,404 daily rows from 1 January 2019 to 30 December 2025. The target is "
    "`target_next_day_modal_price`, a strict one-day-ahead forecast. All benchmark results in this paper use a frozen static snapshot "
    "built from these sources. The deployed system refreshes the serving dataset through the same APIs on a live schedule."
)
p(
    "Rather than a random split, which would leak future information through overlapping lag windows, we use the chronological "
    "partition in Table 2. The 2024 slice doubles as the CQR calibration set (Section 8), and the 2025 slice is the single frozen "
    "test set against which every model in Section 7 is scored, with a fixed random seed of 42."
)
table(
    "Canonical 2025 out-of-sample benchmark (19,240 rows).",
    ["Model", "MAE", "RMSE", "MAPE %", "ΔMAE %"],
    [
        ["Naive persistence", "69.37", "139.09", "1.34", "0.00"],
        ["Ridge regression", "56.58", "113.60", "1.11", "+18.44"],
        ["XGBoost", "80.40", "219.94", "1.29", "−15.90"],
        ["CatBoost", "98.55", "230.27", "1.71", "−42.06"],
        ["LightGBM (P50)", "82.00", "225.66", "1.28", "−18.21"],
        ["LSTM (2L)", "115.70", "289.46", "2.02", "−66.79"],
        ["GRU (2L)", "139.98", "388.12", "1.88", "−101.79"],
        ["TFT", "84.75", "176.99", "1.66", "−22.17"],
    ],
    [1900, 1100, 1200, 1344, 1345],
)
table(
    "Chronological train/validation/test partition.",
    ["Split", "Date range", "Rows", "Role"],
    [
        ["Train", "2019–2023", "96,766", "Model fitting"],
        ["Validation", "2024", "19,398", "Tuning, CQR calibration"],
        ["Test", "2025", "19,240", "Frozen out-of-sample evaluation"],
    ],
    [1500, 1700, 1400, 2289],
)

h1("Feature Engineering")
h2("Canonical Feature Set")
p(
    "The 47 features fall into six groups: (i) price dynamics – lags at 1, 2, 3 days, 1 and 4 weeks, and 52 weeks, 7- and 21-day "
    "exponential moving averages, 7-day velocity, 30-day volatility, and a rolling reversal signal; (ii) arrival dynamics – arrival "
    "ratio against a 30-day rolling mean, arrival velocity, and an arrival-price divergence signal; (iii) weather stress – rainfall, "
    "temperature range, 14-day rolling rainfall, consecutive dry-day counts, and a heat-wave flag; (iv) vegetation health – NDVI mean, "
    "its 4-week momentum, and a rainfall-NDVI interaction; (v) calendar/festival effects – cyclically encoded month and day-of-week, "
    "a peak-harvest indicator, and festival anticipation/hangover scores; and (vi) spatial structure – hub distance, hub price "
    "differential, and spatial price gradient. All are computed inside the same module used both offline and at live inference, "
    "which is what actually prevents train/serve skew, a surprisingly common failure mode we deliberately engineered against."
)
h2("Multicollinearity Diagnostics")
p(
    "Because several price-dynamics features are near-duplicates over short horizons, a variance inflation factor (VIF) analysis was "
    "run before finalizing the set. `price_lag_1d` and `price_ema_7d` both come out with a VIF above 6,800, so almost all of the "
    "variance in each one is explained by the other regressors. `price_velocity_7d` is much lower at 3.53, and the weather, vegetation, "
    "and arrival features sit between 1.05 and 1.30, which means they are essentially uncorrelated with the price-lag block. None of "
    "this is surprising. Yesterday's price and a 7-day moving average of price are bound to move together. Tree ensembles can tolerate "
    "that overlap, but it is why ordinary least squares would be numerically unstable here, and why Ridge's shrinkage [11] was the right linear baseline."
)

h1("Statistical Characterization of the Price Series")
h2("Non-Stationarity")
p(
    "Table 3 gives the Augmented Dickey–Fuller statistics [2] for the ten commodities. The unit-root null is not rejected at the 5% "
    "level for any, but p-values ran from 0.075 for Soyabean up to 0.60 for Gram. None of these price series is stationary in levels. "
    "They drift around a fixed mean, which is why we feed the models differenced or ratio-based features and not raw price levels."
)
table(
    "Augmented Dickey–Fuller stationarity test (modal price).",
    ["Commodity", "ADF stat", "p-value", "Stationary at 5%"],
    [
        ["Chilli Red", "−1.991", "0.291", "No"],
        ["Gram (Chana)", "−1.369", "0.597", "No"],
        ["Maize", "−2.150", "0.225", "No"],
        ["Mustard", "−2.135", "0.231", "No"],
        ["Onion", "−2.238", "0.193", "No"],
        ["Paddy (Dhan)", "−2.313", "0.168", "No"],
        ["Potato", "−1.732", "0.415", "No"],
        ["Soyabean", "−2.697", "0.075", "No"],
        ["Tomato", "−2.267", "0.183", "No"],
        ["Wheat", "−2.232", "0.195", "No"],
    ],
    [2200, 1563, 1563, 1563],
)
h2("Serial Dependence and Near-Martingale Behavior")
p(
    "On the pooled series, the Ljung–Box statistic [16] is huge at every lag we tested: 13,447.5 at lag 1 up to 198,755.2 at lag 30 "
    "with p ≈ 0 throughout. Heavy autocorrelation is clear, but the one-day persistence tells us more. For every commodity, the "
    "correlation between y_t and y_{t+1} is above 0.97, and it reaches 0.997 for Paddy. Simply predicting that tomorrow's price will "
    "match today's already lands within 1.34% MAPE, as the Section 7 benchmark confirms. This near-martingale behavior is the key "
    "to reading the Section 7 results. A model that fails to outperform persistence is not broken. It is taking on a very strong opponent."
)
h2("Granger Causality of Exogenous Drivers")
p(
    "We screened three candidate drivers, namely rainfall, arrivals, and maximum temperature, for Granger causality [3] across 53 "
    "commodity-mandi groups. Because it means running a lot of tests, we applied both a raw significance threshold and a "
    "Benjamini–Hochberg FDR correction to control the false discovery rate. Arrivals Granger-cause price in 100% of groups, raw or "
    "FDR-adjusted, which fits intuition, since arrivals are the nearest thing this dataset has to a direct supply signal. Maximum "
    "temperature is significant in 92.45% of groups. Rainfall is significant in 71.7% raw, dropping to 60.38% after FDR correction. "
    "This ordering (arrivals ahead of temperature, and temperature ahead of rainfall) is a useful sanity check that the model is "
    "picking up a supply-driven mechanism rather than a seasonal-correlation artifact."
)

h1("Forecasting Models and Experimental Protocol")
p(
    "Eight models are evaluated on the identical 2025 partition from Section 3: naive persistence; Ridge regression [11] on all 47 "
    "features; XGBoost [4] and CatBoost [6]; LightGBM [5], trained with a pinball loss at τ = 0.5 for the point comparison and at "
    "τ ∈ {0.1, 0.5, 0.9} for Section 8, the model actually deployed in production. For a target quantile τ, prediction q̂, and "
    "observation y, the pinball loss minimized during training is"
)
eq("L_τ(y, q̂) = τ(y − q̂) if y ≥ q̂, and (τ − 1)(y − q̂) if y < q̂.")
p(
    "LSTM and GRU [7], [8] are two-layer PyTorch recurrent networks (64 hidden units, dropout 0.15, Huber loss, Adam, 7-day windows), "
    "trained as a fixed validation-tuned prototype rather than an exhaustively searched configuration. The Temporal Fusion Transformer "
    "[9] uses d_model = 64, 4 heads, dropout 0.1, AdamW, 30-day windows, and a loss selected on the 2024 validation split. All sequence "
    "models build sliding windows grouped strictly by commodity and mandi so a window never crosses a market boundary, and every "
    "categorical encoding and missing-value statistic is fit on the training split only."
)

h1("Results")
h2("Point Forecast Accuracy")
p(
    "Table 1 reports the full benchmark on the frozen 2025 test set. Ridge is the strongest point-accuracy model by a clear margin "
    "(MAE Rs. 56.58 versus the naive baseline's Rs. 69.37, an 18.44% improvement). Every tree-based and deep-learning model "
    "underperforms the naive baseline on MAE, and Ridge, XGBoost, and LightGBM manage a small MAPE improvement. This is not, we think, "
    "a sign of poor implementation so much as the near-martingale behavior from Section 5.2: when the honest signal-to-noise ratio is "
    "this low, extra model flexibility mostly buys the ability to overfit noise rather than extract new signal. We still went with "
    "LightGBM for production, though not because of point accuracy. The reason is that it facilitates asymmetric pinball training at "
    "arbitrary quantiles out of the box, and Section 8 rests on that very fact."
)
p(
    "Aggregate MAE favors Ridge over LightGBM P50, but the commodity-level comparison (Table 4) shows LightGBM P50 beats naive "
    "persistence on seven of ten commodities, with MAE improvements from 5.9% to 22.4% on Maize, Potato, Paddy (Dhan), Onion, Wheat, "
    "Tomato, and Soyabean, while Chilli Red, Mustard, and Gram (Chana) degrade sharply. That pattern is consistent with thin or volatile "
    "series where extra tree capacity overfits beyond the martingale baseline."
)
table(
    "Per-commodity 2025 test: LightGBM P50 versus naive persistence (MAE, Rs./quintal).",
    ["Commodity", "Naive", "LGB P50", "ΔMAE %"],
    [
        ["Maize", "22.18", "17.22", "+22.36"],
        ["Potato", "25.74", "20.29", "+21.17"],
        ["Paddy (Dhan)", "21.03", "17.63", "+16.17"],
        ["Onion", "56.28", "47.55", "+15.51"],
        ["Wheat", "19.52", "17.33", "+11.22"],
        ["Tomato", "76.03", "71.16", "+6.41"],
        ["Soyabean", "66.48", "62.58", "+5.87"],
        ["Gram (Chana)", "66.06", "69.07", "−4.56"],
        ["Chilli Red", "355.32", "511.36", "−43.92"],
        ["Mustard", "71.18", "114.71", "−61.15"],
    ],
    [2200, 1463, 1563, 1663],
)
h2("Statistical Significance of Model Differences")
p(
    "Gaps in point metrics can often be caused by a handful of volatile days, without indicating a systematic difference, so we "
    "performed Diebold–Mariano tests [14] with a Newey–West HAC estimator (7 lags) [15], comparing LightGBM's daily loss series "
    "against those of Ridge, XGBoost, and CatBoost. Table 5 shows Ridge's advantage over LightGBM under absolute-error loss is "
    "extremely significant (DM = −8.094, p < 0.0001), not a false positive due to the choice of test window, and LightGBM's advantage "
    "over CatBoost is likewise significant in the opposite direction (DM = 13.744). The LightGBM-versus-XGBoost comparison is more "
    "interesting: significant under absolute-error loss (p = 0.016) but not under squared-error loss (p = 0.115) or MAPE (p = 0.937), "
    "meaning the two trade off differently depending on how errors are penalized rather than one being unambiguously better."
)
table(
    "Diebold–Mariano tests: LightGBM versus competitors (absolute-error loss).",
    ["Competitor", "DM stat", "p-value", "Significant"],
    [
        ["Ridge regression", "−8.094", "< 0.0001", "Yes"],
        ["XGBoost", "−2.416", "0.0157", "Yes"],
        ["CatBoost", "13.744", "< 0.0001", "Yes"],
    ],
    [2200, 1563, 1563, 1563],
)

h1("Uncertainty Quantification via Conformal Calibration")
p(
    "A single point forecast is of limited use to a farmer deciding whether to sell today or wait, so production outputs a calibrated "
    "P10/P50/P90 band. Raw LightGBM quantile outputs achieved only 76.69% empirical coverage against an 80% nominal target, mean "
    "interval width Rs. 222.22/quintal, and 652 instances of quantile crossing (predicted P10 exceeding predicted P90). We corrected "
    "both problems with Mondrian group-conditional CQR [13], calibrated per botanical group on the 2024 partition. For lower and upper "
    "quantile predictors q̂_lo and q̂_hi and calibration residual y_i, the conformity score is"
)
eq("E_i = max( q̂_lo(x_i) − y_i, y_i − q̂_hi(x_i) ),")
p("and the calibrated interval at a test point x uses the (1 − α) empirical quantile of the calibration scores:")
eq("Ĉ(x) = [ q̂_lo(x) − Q_{1−α}(E), q̂_hi(x) + Q_{1−α}(E) ].")
p(
    "Table 6 shows the resulting per-group coverage and width. Overall coverage rose to 79.49% (within 0.51 points of the target) "
    "and every quantile-crossing violation was removed via post-hoc monotonic rearrangement. The group breakdown is more informative "
    "than the headline number: perishable TOP and food grains calibrate close to nominal with tight bands, while oilseeds and spices "
    "under-cover at 75.99% with a much wider band (Rs. 555.65/quintal), consistent with thinner, noisier trading in that group."
)
table(
    "Mondrian group-conditional CQR results (2025 test set).",
    ["Group", "Rows", "Coverage %", "MPIW"],
    [
        ["Perishable TOP", "6,500", "79.40", "145.03"],
        ["Food grains", "6,188", "82.29", "64.16"],
        ["Pulses", "1,820", "81.48", "278.64"],
        ["Oilseeds and spices", "4,732", "75.99", "555.65"],
        ["Overall (target 80%)", "19,240", "79.49", "228.78"],
    ],
    [2500, 1463, 1463, 1463],
)

h1("Interpretability and Spatial Robustness")
h2("SHAP-Based Feature Attribution")
p(
    "Figure 1 plots the ten features with the highest mean absolute SHAP value [17] for the production LightGBM model. As expected "
    "from Section 5.2, the single most influential feature by a wide margin is yesterday's price, followed by the 7-day EMA and the "
    "two-day lag. What stands out further down the ranking is that a commodity price-percentile rank and a rolling price-reversal "
    "signal both register non-trivial attribution despite trailing the lag features, suggesting the model is not purely a glorified "
    "persistence rule. It does pick up distributional and reversal signal on top of the dominant autocorrelation term, even if that "
    "contribution is modest in absolute terms."
)
h2("Leave-One-Mandi-Out Spatial Validation")
p(
    "A model that only works for mandis seen during training has limited use for expansion to new markets, so the pipeline was "
    "retrained holding out each mandi entirely and scored on the held-out market. Figure 2 shows generalization is strong across "
    "the board (R² ≥ 0.994 for every held-out mandi), but absolute error varies considerably: Khanna's held-out MAE is a tight "
    "Rs. 15.14/quintal, while Azadpur, by far the largest and most volatile wholesale terminal in the dataset, reaches Rs. 276.53/quintal. "
    "That roughly 18-fold spread is not a spatial-generalization failure so much as a reflection of Azadpur's intrinsically higher "
    "price level and volatility. Its relative error (MAPE 2.25%) sits much closer to the other mandis than the absolute figure suggests."
)
h2("Qualitative Validation Through Historical Shock Events")
p(
    "This subsection provides qualitative, post-hoc triage against documented events in our evidence base, not supervised "
    "shock-detection evaluation with labeled precision or recall. The anomaly-detection layer was also cross-checked against four "
    "documented supply disruptions already logged in the project's evidence base: the March–May 2020 COVID-19 transport lockdown "
    "(arrival ratio collapsing below 0.25 across Azadpur, Agra, Lasalgaon, and Mathura); unseasonal October–November 2021 rains "
    "damaging Kharif onion and tomato crops feeding Lasalgaon, Azadpur, and Kolkata; a February–March 2022 terminal heatwave during "
    "wheat grain-filling at Karnal, Khanna, and Agra; and a July–August 2023 monsoon-driven supply deficit affecting Azadpur, Kolkata, "
    "and Guntur. In all cases, the characteristic signature of the event is found in the underlying data: an arrival ratio, price "
    "velocity, an accumulation of rainfall, or a heat-stress-day count that crosses a threshold. This gives us confidence that the "
    "anomalies detected are authentic events that can be verified externally and not just statistical artifacts."
)

h1("Discussion")
p(
    "In addition to the performance metrics reported in Table 1, two qualitative observations are worth emphasizing. The first is "
    "that a regularized linear model achieved superior point accuracy to all tree ensembles and deep sequence models. This finding "
    "is not damning to the more elaborate approaches, but is consistent with the observation that daily mandi prices exhibit properties "
    "of a martingale, and that the marginal accuracy gains of more complex model families come at the cost of calibrated uncertainty "
    "and shock detection. The second is the Granger-causality ordering implied by our results, with arrivals as the predominant "
    "covariate, followed by temperature, then rainfall. This supports a view that the feature set captures a genuine supply-demand "
    "mechanism, rather than a spurious correlation induced by the training window."
)
p(
    "The results also have practical limits. The horizon evaluated throughout is strictly one day ahead. A farmer deciding whether "
    "to wait a full week needs a multi-step forecast, outside this benchmark's scope. The production advisory currently chains the "
    "one-step model recursively, which is known to compound uncertainty, and is a natural direction for follow-up work. The "
    "oilseeds and spices group's under-coverage in Table 6 also suggests the four-group Mondrian partition may be too coarse for "
    "thinly traded commodities, and a finer per-commodity calibration group is worth testing even though it would shrink the "
    "calibration sample per group."
)

h1("Conclusion and Future Work")
p(
    "This paper evaluated a multimodal agricultural price forecasting pipeline built on real Agmarknet, NASA POWER, and Sentinel-2 "
    "NDVI data spanning ten commodities and ten mandis over seven years. Daily APMC modal prices are non-stationary, heavily "
    "autocorrelated, and close to martingale in their one-day dynamics, which explains why a regularized linear baseline outperforms "
    "considerably more complex models on point accuracy, a result corroborated by Diebold–Mariano tests rather than asserted from raw "
    "metric differences alone. Because point accuracy is not the whole story for a farmer-facing tool, Mondrian group-conditional CQR "
    "closes most of the coverage gap left by raw quantile predictions (76.69% to 79.49% against an 80% target) while removing all "
    "quantile-crossing violations, and the resulting model generalizes spatially to unseen mandis with R² ≥ 0.994 in every "
    "leave-one-mandi-out fold. Future work should extend to genuine multi-step horizons, test finer conformal calibration groups "
    "for thinly traded commodities, and evaluate whether satellite-derived arrival forecasts upstream of the price model can push "
    "predictive skill beyond what the persistence-dominated daily series currently allows."
)
BLOCKS.append((
    "ack",
    "The authors thank the maintainers of the Agmarknet/data.gov.in open data portal and the NASA POWER project for the public data feeds this study relies on.",
))
BLOCKS.append((
    "disclosure",
    "The authors have no competing interests to declare that are relevant to the content of this article.",
))
BLOCKS.append(("refs", [
    "Box, G.E.P., Jenkins, G.M.: Time Series Analysis: Forecasting and Control. Holden-Day, San Francisco (1970)",
    "Dickey, D.A., Fuller, W.A.: Distribution of the estimators for autoregressive time series with a unit root. Journal of the American Statistical Association {b}74{/b}(366), 427–431 (1979)",
    "Granger, C.W.J.: Investigating causal relations by econometric models and cross-spectral methods. Econometrica {b}37{/b}(3), 424–438 (1969)",
    "Chen, T., Guestrin, C.: XGBoost: A scalable tree boosting system. In: Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, pp. 785–794 (2016)",
    "Ke, G., et al.: LightGBM: A highly efficient gradient boosting decision tree. In: Advances in Neural Information Processing Systems, vol. 30, pp. 3146–3154 (2017)",
    "Prokhorenkova, L., Gusev, G., Vorobev, A., Dorogush, A.V., Gulin, A.: CatBoost: Unbiased boosting with categorical features. In: Advances in Neural Information Processing Systems, vol. 31, pp. 6638–6648 (2018)",
    "Hochreiter, S., Schmidhuber, J.: Long short-term memory. Neural Computation {b}9{/b}(8), 1735–1780 (1997)",
    "Cho, K., et al.: Learning phrase representations using RNN encoder-decoder for statistical machine translation. In: Proceedings of the 2014 Conference on Empirical Methods in Natural Language Processing, pp. 1724–1734 (2014)",
    "Lim, B., Arık, S.Ö., Loeff, N., Pfister, T.: Temporal fusion transformers for interpretable multi-horizon time series forecasting. International Journal of Forecasting {b}37{/b}(4), 1748–1764 (2021)",
    "Koenker, R., Bassett, G.: Regression quantiles. Econometrica {b}46{/b}(1), 33–50 (1978)",
    "Hoerl, A.E., Kennard, R.W.: Ridge regression: Biased estimation for nonorthogonal problems. Technometrics {b}12{/b}(1), 55–67 (1970)",
    "Vovk, V., Gammerman, A., Shafer, G.: Algorithmic Learning in a Random World. Springer, New York (2005)",
    "Romano, Y., Patterson, E., Candès, E.J.: Conformalized quantile regression. In: Advances in Neural Information Processing Systems, vol. 32, pp. 3543–3553 (2019)",
    "Diebold, F.X., Mariano, R.S.: Comparing predictive accuracy. Journal of Business and Economic Statistics {b}13{/b}(3), 253–263 (1995)",
    "Newey, W.K., West, K.D.: A simple, positive semi-definite, heteroskedasticity and autocorrelation consistent covariance matrix. Econometrica {b}55{/b}(3), 703–708 (1987)",
    "Ljung, G.M., Box, G.E.P.: On a measure of lack of fit in time series models. Biometrika {b}65{/b}(2), 297–303 (1978)",
    "Lundberg, S.M., Lee, S.-I.: A unified approach to interpreting model predictions. In: Advances in Neural Information Processing Systems, vol. 30, pp. 4765–4774 (2017)",
    "Purohit, A., Panigrahi, B.K., Sethy, H., Behera, B.: Time series forecasting of price of agricultural products using hybrid methods. Applied Artificial Intelligence {b}35{/b}(14), 1936–1967 (2021)",
    "Kumar, P., et al.: Forecasting onion price for Varanasi market of Uttar Pradesh. Indian Journal of Agricultural Sciences {b}91{/b}(2), 249–253 (2021)",
    "Paul, R.K., et al.: Machine learning techniques for forecasting agricultural prices: A case of brinjal in Odisha, India. PLoS ONE {b}17{/b}(7), e0270553 (2022)",
    "Prakash, P., et al.: Forecasting of sweet potato (Ipomoea batatas L.) prices in India. Indian Journal of Extension Education {b}58{/b}(2), 15–20 (2022)",
    "Guo, H., Woodruff, A., Yadav, A.: Improving lives of indebted farmers using deep learning: Predicting agricultural produce prices using convolutional neural networks. In: Proceedings of the AAAI Conference on Artificial Intelligence, vol. 34, pp. 13253–13260 (2020)",
]))


def image_xml(rel_id: str, name: str, cx: int, cy: int, doc_id: int) -> str:
    return (
        '<w:p><w:pPr><w:jc w:val="center"/><w:ind w:firstLine="0"/></w:pPr><w:r><w:drawing '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f'<wp:inline distT="0" distB="0" distL="0" distR="0">'
        f'<wp:extent cx="{cx}" cy="{cy}"/>'
        '<wp:effectExtent l="0" t="0" r="0" b="0"/>'
        f'<wp:docPr id="{doc_id}" name="{escape(name)}"/>'
        '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
        '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        '<pic:pic><pic:nvPicPr>'
        f'<pic:cNvPr id="{doc_id}" name="{escape(name)}"/><pic:cNvPicPr/>'
        '</pic:nvPicPr><pic:blipFill>'
        f'<a:blip r:embed="{rel_id}"/><a:stretch><a:fillRect/></a:stretch>'
        '</pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/>'
        f'<a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
        '</a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>'
    )


def emit(shap: Path, lomo: Path) -> tuple[str, dict[str, Path]]:
    media = {
        "rIdImg1": shap,
        "rIdImg2": lomo,
    }
    # 12.2 cm wide. Heights follow the 1500x860 image.
    cx = 4389120
    cy = int(cx * 860 / 1500)
    images = {"rIdImg1": (shap, cx, cy), "rIdImg2": (lomo, cx, cy)}
    chunks: list[str] = []
    table_no = 0
    fig_no = 0
    eq_no = 0
    image_index = 0
    previous = "head"
    title = "CropLens AI: APMC Market Intelligence, Supply Shock Detection & Procurement Intelligence Platform"
    chunks.append(B.paragraph("papertitle", B.run(title)))
    chunks.append(B.paragraph("author", B.run(
        "Sahil Aggarwal, Manuraj Tomar, Krishan Kant Jha, Hemant Raghav, Divya Parashar, and Lokendra Sachan"
    )))
    emails = (
        "sahil.aggarwal@abes.ac.in, manuraj.tomar@abes.ac.in, krishankant4019@gmail.com, "
        "hr24740@gmail.com, parashardivy@gmail.com, lokendrasachan20@gmail.com"
    )
    chunks.append(B.paragraph(
        "address",
        B.run("ABES Engineering College, Ghaziabad, India") + "<w:r><w:br/></w:r>" + B.run(emails, code=True),
    ))
    chunks.append(B.paragraph(
        "abstract",
        B.run("Abstract. ", bold=True) + B.run(ABSTRACT),
        '<w:spacing w:after="0"/><w:ind w:firstLine="0"/>',
    ))
    chunks.append(B.paragraph(
        "keywords",
        B.run("Keywords:", bold=True) + B.run(
            " APMC mandi, agricultural price forecasting, Agmarknet, uncertainty quantification, conformal prediction, quantile regression, wholesale modal price, India."
        ),
    ))
    pending_images = [("rIdImg1", "Figure 1"), ("rIdImg2", "Figure 2")]
    captions = [
        "Top 10 SHAP feature attributions, production LightGBM model.",
        "Leave-one-mandi-out holdout MAE. All held-out folds achieve R² ≥ 0.994.",
    ]
    for block in BLOCKS:
        kind = block[0]
        if kind == "h1":
            chunks.append(B.paragraph("heading1", B.run(block[1])))
            previous = "head"
        elif kind == "h2":
            if block[1] == "SHAP-Based Feature Attribution":
                chunks.append(B.paragraph("heading2", B.run(block[1])))
                previous = "head"
            elif block[1] == "Leave-One-Mandi-Out Spatial Validation":
                chunks.append(B.paragraph("heading2", B.run(block[1])))
                previous = "head"
            else:
                chunks.append(B.paragraph("heading2", B.run(block[1])))
                previous = "head"
        elif kind == "p":
            style = "p1a" if previous in {"head", "table", "fig", "eq", "ul"} else None
            chunks.append(B.paragraph(style, B.rich_runs(block[1])))
            previous = "p"
            if "Figure 1 plots" in block[1]:
                rel, _name = pending_images[0]
                _path, icx, icy = images[rel]
                chunks.append(image_xml(rel, "fig1.png", icx, icy, 11))
                fig_no += 1
                chunks.append(B.paragraph(
                    "figurecaption",
                    B.run("Fig. ", bold=True) + B.seq_field("Figure", fig_no, bold=True) + B.run(". ", bold=True) + B.rich_runs(captions[0]),
                    '<w:jc w:val="center"/>',
                ))
                previous = "fig"
            elif "Figure 2 shows" in block[1]:
                rel, _name = pending_images[1]
                _path, icx, icy = images[rel]
                chunks.append(image_xml(rel, "fig2.png", icx, icy, 12))
                fig_no += 1
                chunks.append(B.paragraph(
                    "figurecaption",
                    B.run("Fig. ", bold=True) + B.seq_field("Figure", fig_no, bold=True) + B.run(". ", bold=True) + B.rich_runs(captions[1]),
                    '<w:jc w:val="both"/>',
                ))
                previous = "fig"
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
                chunks.append(B.paragraph("bulletitem", B.rich_runs(item), spacing))
            previous = "ul"
        elif kind == "eq":
            eq_no += 1
            chunks.append(B.equation_xml(block[1], eq_no))
            previous = "eq"
        elif kind == "table":
            table_no += 1
            _, caption, headers, rows, widths = block
            chunks.append(B.table_xml(caption, headers, rows, widths, table_no))
            previous = "table"
        elif kind == "ack":
            chunks.append(B.paragraph(
                "acknowlegments",
                '<w:r><w:rPr><w:rStyle w:val="heading3"/></w:rPr><w:t>Acknowledgments.</w:t></w:r>' + B.run(" " + block[1]),
            ))
        elif kind == "disclosure":
            chunks.append(B.paragraph(
                "acknowlegments",
                '<w:r><w:rPr><w:rStyle w:val="heading3"/></w:rPr><w:t>Disclosure of Interests.</w:t></w:r>' + B.run(" " + block[1]),
            ))
        elif kind == "refs":
            chunks.append(B.paragraph(
                "heading1",
                B.run("References"),
                '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="0"/></w:numPr><w:ind w:left="567" w:hanging="567"/>',
            ))
            for item in block[1]:
                chunks.append(B.paragraph("referenceitem", B.rich_runs(item), '<w:ind w:left="510" w:hanging="397"/>'))
    print("abstract words", len(ABSTRACT.split()), "tables", table_no, "figs", fig_no, "eqs", eq_no)
    return "".join(chunks), {rel: path for rel, (path, _cx, _cy) in images.items()}


def build(body: str, media: dict[str, Path]) -> None:
    skip_prefixes = ("word/vba", "customUI/", "word/charts/")
    with zipfile.ZipFile(TEMPLATE) as source:
        payload: dict[str, bytes] = {}
        for info in source.infolist():
            if info.filename.startswith(skip_prefixes) or info.filename.endswith("/"):
                continue
            raw = source.read(info.filename)
            name = info.filename
            if name.endswith(".xml") or name.endswith(".rels"):
                text = raw.decode("utf-8")
                if name == "word/document.xml":
                    start = text.find("<w:body>") + len("<w:body>")
                    end = text.rfind("<w:sectPr")
                    text = text[:start] + body + text[end:]
                elif name == "word/header1.xml":
                    text = text.replace("F. Author and S. Author", "")
                    text = text.replace("S. Aggarwal et al.", "")
                elif name == "word/header2.xml":
                    text = text.replace(
                        "Contribution Title (shortened if too long)",
                        "CropLens AI: APMC Market Intelligence",
                    )
                elif name == "word/_rels/document.xml.rels":
                    text = text.replace(
                        "</Relationships>",
                        '<Relationship Id="rIdImg1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/fig1.png"/>'
                        '<Relationship Id="rIdImg2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/fig2.png"/>'
                        "</Relationships>",
                    )
                    for rel in ("rId1", "rId9", "rId10"):
                        text = __import__("re").sub(rf'\s*<Relationship Id="{rel}"[^>]*/>', "", text)
                elif name == "[Content_Types].xml":
                    text = text.replace('<Default Extension="bin" ContentType="application/vnd.ms-office.vbaProject"/>', "")
                    text = text.replace(
                        "application/vnd.ms-word.document.macroEnabled.main+xml",
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml",
                    )
                    text = __import__("re").sub(r'\s*<Override PartName="/word/vbaData.xml"[^>]*/>', "", text)
                    text = __import__("re").sub(r'\s*<Override PartName="/word/charts/chart1.xml"[^>]*/>', "", text)
                elif name == "_rels/.rels":
                    text = __import__("re").sub(r'<Relationship Id="R2f9a12ed56c04698"[^>]*/>', "", text)
                elif name == "docProps/core.xml":
                    title = "CropLens AI: APMC Market Intelligence, Supply Shock Detection &amp; Procurement Intelligence Platform"
                    text = text.replace("<dc:creator></dc:creator>", "<dc:creator>Sahil Aggarwal</dc:creator>")
                    text = text.replace("<dc:creator/>", "<dc:creator>Sahil Aggarwal</dc:creator>")
                    text = text.replace(
                        "<dc:description>Styles and macros for Springer Lecture Notes</dc:description>",
                        f"<dc:title>{title}</dc:title><dc:description>Springer proceedings manuscript</dc:description>",
                    )
                payload[name] = text.encode("utf-8")
            else:
                payload[name] = raw
    payload["word/media/fig1.png"] = media["rIdImg1"].read_bytes()
    payload["word/media/fig2.png"] = media["rIdImg2"].read_bytes()
    for output in (DOCX, DOCX_DL):
        output.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as target:
            for name, blob in payload.items():
                target.writestr(name, blob)
        print(output, output.stat().st_size)


if __name__ == "__main__":
    shap_path, lomo_path = make_figures()
    document_body, media_paths = emit(shap_path, lomo_path)
    build(document_body, media_paths)
