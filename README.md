# When is Almaty's air dangerous — and can we warn residents a day ahead?

CSS 330 Data Wrangling and Visualization · Final project "From Raw Data to Data Story"

**Audience:** Almaty city Department of Ecology & Environment and a residents' air-alert service.
**Team:** Arnur — data & wrangling · Arunay — analysis & dashboard · Nuray — model, app & story
**Live app:** <https://almaty-air-alert.streamlit.app> (Streamlit Community Cloud; first load after a quiet period can take ~30 s)

## Key findings
| | |
|---|---|
| How bad? | Almaty's daily mean is **≈ 29 µg/m³ — 1.9× the WHO 24-h guideline**; 28 % of days are alert days (≥ 35.5 µg/m³). Tashkent and Dushanbe are worse (Kruskal–Wallis p < 10⁻⁶⁰). |
| When? | **All 157 alert days fall in the heating season** (15 Oct – 15 Apr). Weekends are not cleaner (p = 0.79) → heating, not traffic. The foothill monitor peaks at **12:00–17:00** because the daytime valley breeze carries smoke uphill. |
| Why? | 5 °C colder → **+23 %** PM2.5, +1 m/s wind → −10 %, rain/snow → −27 %, doubling mixing height → −13 % (OLS on log PM2.5, Newey–West errors, R² = 0.61). |
| Warn a day ahead? | Gradient boosting, walk-forward validated on 396 unseen days: **catches 85 % of alert days** (CAMS global model: 43 %), 18 % lower error than persistence. |

## Data sources (raw, combined on city + hour)
| Source | Content | Licence |
|---|---|---|
| [OpenAQ open-data archive](https://openaq-data-archive.s3.amazonaws.com) (AWS Open Data) | hourly PM2.5, U.S. Embassy/Consulate reference monitors: Almaty (id 8876), Bishkek (8827 + duplicate 8225), Tashkent (8881), Dushanbe (8684) | OpenAQ redistributes under provider terms; U.S. Government (State Dept / AirNow) data are public domain |
| [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) (ERA5 / ERA5-Land) | hourly temperature, humidity, dew point, precipitation, snowfall, pressure, cloud, wind, boundary-layer height | CC BY 4.0 |
| [Open-Meteo Air-Quality API](https://open-meteo.com/en/docs/air-quality-api) (Copernicus CAMS) | hourly modelled PM2.5 / PM10 | CC BY 4.0, contains modified Copernicus data |

Period: 1 Sep 2023 – 14 Nov 2025. The OpenAQ v3 API requires a key, so we read the public S3 archive; the
station ids were found by probing the archive (location ids 8000–10500, filtered to Central Asia).

## Repository structure
```
├── run_all.py                  # reproduce everything (optionally downloads raw data first)
├── requirements.txt
├── app/
│   ├── app.py                  # small Streamlit app "Almaty Air Alert"
│   └── model.joblib            # final model refitted on all days
├── src/
│   ├── download_data.py        # step 0: raw downloads -> data/raw (no cleaning)
│   ├── forecast_features.py    # next-day model features (shared by notebook logic, training and app)
│   ├── train_app_model.py      # refits the final model for the app
│   ├── style.py                # shared constants, thresholds, chart style
│   ├── py_to_ipynb.py          # builds notebooks from notebooks/_src/*.py
│   ├── build_report.py         # report/report.docx from outputs
│   └── build_slides.py         # slides/Almaty_PM25_slides.pptx from outputs
├── notebooks/
│   ├── 01_wrangling.ipynb      # raw -> clean hourly & daily tables + wrangling log
│   ├── 02_analysis.ipynb       # stats, correlations, group-by/pivots, tests, regression, CAMS check
│   ├── 03_forecast_model.ipynb # baselines vs boosting, walk-forward validation, anomalies, Power BI export
│   └── _src/*.py               # same notebooks as plain text (diff-friendly)
├── data/raw/                   # untouched downloads (OpenAQ gz CSV, Open-Meteo JSON)
├── data/processed/             # hourly_clean.csv, daily_clean.csv, wrangling_log.csv
├── outputs/figures, outputs/tables
├── dashboard/                  # Almaty_PM25_dashboard.pbix (+ .pdf export), data/*.csv, powerbi_setup.md, theme
├── report/                     # report.docx / report.pdf (4 pages)
└── slides/                     # Almaty_PM25_slides.pptx / .pdf (16 slides with speaker notes)
```

## How to reproduce
```bash
python -m pip install -r requirements.txt
python run_all.py --download     # downloads raw data (~3-6 min) and runs notebooks 01 -> 03
python run_all.py                # rerun notebooks only, using data/raw
python src/build_report.py       # optional: rebuild report.docx
python src/build_slides.py       # optional: rebuild slides
```
Tested with Python 3.14, pandas 3.0, scikit-learn 1.9, statsmodels 0.15.

**VS Code:** open the `almaty-pm25-data-story` folder (File → Open Folder), then *Run and Debug* (Ctrl+Shift+D)
→ pick a configuration from `.vscode/launch.json` → F5:
`1. Almaty Air Alert app (Streamlit)` · `2. Run whole project` · `3. Download raw data, then run whole project` ·
`4. Rebuild report` · `5. Rebuild slides`. Opening `app/app.py` and pressing ▶ *Run Python File* also works — the app
relaunches itself through Streamlit. Select your own Python interpreter (Ctrl+Shift+P → *Python: Select Interpreter*)
if `.vscode/settings.json` points to a path that does not exist on your computer.

**Small app (Almaty Air Alert):**
```bash
python -m streamlit run app/app.py     # opens http://localhost:8501
```
Mobile-style design (cream background, rounded cards, bottom navigation, a cloud mascot whose mood and colour follow
the AQI category); best viewed in a phone-width window.
* **Tomorrow** — fetches tomorrow's weather and CAMS forecast from Open-Meteo (no key) and predicts tomorrow's daily
  PM2.5 with the gradient-boosting model: AQI category, 80 % range and chance of an alert day (both from the model's
  real walk-forward errors), plus advice in Kazakh / Russian / English.
* **3 days** — recursive outlook for days 2–3 (less certain, wider ranges).
* **Map** — the four capitals from the project's cleaned data (heating-season mean, all-days mean, % alert days).
* **History** — the honest walk-forward forecasts for any day Oct 2024 – Nov 2025 vs observed and CAMS.
* **Settings** — language, alert threshold (recomputes recall/precision), recent PM2.5 and weather inputs.

The app model (`app/model.joblib`) is refitted on all days by `src/train_app_model.py` (run automatically by
`run_all.py`); features are built by `src/forecast_features.py`, identical to notebook 03.

**Deploy the app (Streamlit Community Cloud, free):**
1. Push this repository to GitHub (public).
2. Go to <https://share.streamlit.io> → sign in with GitHub → **Create app** → *Deploy a public app from GitHub*.
3. Repository = this repo, branch = `main`, main file path = `app/app.py`; in *Advanced settings* pick Python 3.12 or 3.13.
4. Deploy. Cloud installs `app/requirements.txt`, reads the theme from `.streamlit/config.toml`, and refits the model
   from `data/processed/daily_clean.csv` if `app/model.joblib` was saved with another scikit-learn version.

The app needs these files in the repo: `app/`, `src/forecast_features.py`, `src/train_app_model.py`,
`data/processed/daily_clean.csv`, `dashboard/data/forecast_almaty.csv`, `.streamlit/config.toml`.

**Dashboard:** open `dashboard/Almaty_PM25_dashboard.pbix` in Power BI Desktop. If the project folder moved,
Home → Transform data → query **DataFolder** → set it to the new `dashboard/data/` path → Close & Apply
(details in `dashboard/powerbi_setup.md`).

## Wrangling summary (what was wrong → what we did)
| Problem in raw data | Rows | Fix |
|---|---|---|
| ozone (ppm) mixed with PM2.5 (µg/m³) in Tashkent files | 12,968 | kept PM2.5 only |
| −999 "no data" code | 2,784 | → missing |
| small negatives (instrument noise) | 1,045 | → 0 |
| Bishkek: corrupt decimal readings (median 1.1 µg/m³ in winter) | 6,619 | → missing |
| mixed UTC offsets, Almaty UTC+6→+5 relabelled late | 214 h | UTC + IANA tz; checked with New-Year fireworks |
| same Bishkek monitor published twice | 376 h | merged |
| one-hour glitches | 13 | Hampel-type filter |
| wind in km/h; BLH gap Jan–Jun 2024 | — | m/s; NaN + flag |
| incomplete days | 463 | daily mean only with ≥ 18 valid hours |

## Methods (by question)
* **Q1–Q3:** summary statistics, Spearman correlations, group-by and pivot tables (month × hour,
  temperature × wind), Kruskal–Wallis + Holm-corrected Mann–Whitney.
* **Q4:** Welch t-test on log PM2.5 (and on weekly means to handle autocorrelation), bootstrap CI,
  chi-square + Cramér's V, OLS on log PM2.5 with Newey–West (HAC) errors, VIF and residual diagnostics.
* **Advanced:** next-day forecast — baselines (persistence, climatology, CAMS, ridge) vs histogram gradient
  boosting; walk-forward monthly validation; alert precision/recall and threshold trade-off; permutation
  importance; residual-based anomaly detection.

## Limitations
ERA5 reanalysis is used as a perfect weather forecast; two winters only; one monitor per city; U.S. Embassy
feeds partly stopped in March 2025; Bishkek data heavily corrupted; coarse reanalysis grid in mountains;
correlation/regression show association, not causation.

## Use of AI tools
AI tools were used for help with code and wording. Every step is documented in the notebooks and each team
member can explain their part.
