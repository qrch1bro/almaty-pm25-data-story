# %% [markdown]
# # 03 · Advanced part — a next-day PM2.5 alert for Almaty
#
# **Question:** at the end of today, can we predict **tomorrow's daily PM2.5** well enough to warn
# residents (alert = daily mean ≥ 35.5 µg/m³, "unhealthy for sensitive groups" or worse)?
#
# **Why this method fits the question.** Notebook 02 showed that PM2.5 depends on (a) yesterday's
# level (smog episodes last several days), (b) tomorrow's weather — cold, low mixing height, no
# precipitation — and (c) the heating season, with non-linear interactions (cold *and* calm is much
# worse than either). Gradient-boosted trees learn such interactions and handle missing inputs (the
# BLH gap) natively.
#
# **Design**
# | element | choice |
# |---|---|
# | target | Almaty daily mean PM2.5 of day **D** (forecast issued at end of day D−1) |
# | inputs | PM2.5 of D−1, D−2, last 3 / 7 days, max and evening mean of D−1; weather of D; calendar; CAMS model value for D |
# | baselines | ① persistence (tomorrow = today) ② monthly climatology ③ CAMS global model ④ ridge regression |
# | improved model | histogram gradient boosting (scikit-learn), log target |
# | validation | **walk-forward**: for every month from Oct 2024 to Nov 2025, train only on days *before* that month, then predict it — no future information leaks into training |
# | metrics | MAE, RMSE, R²; for alerts precision, recall, F1; skill vs persistence |
#
# **Important assumption (limitation):** for "tomorrow's weather" we use the ERA5 reanalysis of that
# day, i.e. a *perfect* weather forecast. A real service would use a 1-day weather forecast, whose
# errors would make results somewhat worse.

# %%
import sys
from pathlib import Path
sys.path.insert(0, str(Path("..").resolve() / "src"))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score, precision_score, recall_score, f1_score, confusion_matrix
from style import *

apply_style()
pd.set_option("display.width", 160)
TAB = ROOT / "outputs" / "tables"; TAB.mkdir(parents=True, exist_ok=True)
daily = pd.read_csv(PROC / "daily_clean.csv", parse_dates=["date_local"])
a = daily[daily["city"].eq("Almaty")].set_index("date_local").sort_index().asfreq("D")

# %% [markdown]
# ## 1. Feature table (one row = one forecast for day D)

# %%
pm = a["pm25_mean"]
X = pd.DataFrame(index=a.index)
X["pm_lag1"] = pm.shift(1)
X["pm_lag2"] = pm.shift(2)
X["pm_mean3"] = pm.shift(1).rolling(3, min_periods=2).mean()
X["pm_mean7"] = pm.shift(1).rolling(7, min_periods=4).mean()
X["pm_max_lag1"] = a["pm25_max"].shift(1)
X["pm_evening_lag1"] = a["pm25_evening"].shift(1)
for col in ["temp_mean", "temp_min", "wind_mean", "blh_mean", "rh_mean", "precip_sum", "snow_sum", "pressure_mean", "cloud_mean"]:
    X[col] = a[col]                              # weather of day D ("forecast")
X["temp_change"] = a["temp_mean"] - a["temp_mean"].shift(1)
X["pressure_change"] = a["pressure_mean"] - a["pressure_mean"].shift(1)
X["cams_pm25"] = a["cams_pm25"]
doy = a.index.dayofyear
X["doy_sin"], X["doy_cos"] = np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)
X["weekday"] = a.index.dayofweek
X["heating"] = heating_season(a.index).astype(int)
y = pm
ok = y.notna() & X["pm_lag1"].notna()
X, y = X[ok], y[ok]
print(f"{len(X)} forecast days, {X.shape[1]} features; BLH missing in {X['blh_mean'].isna().mean():.0%} of rows")
X.describe().T.round(1)[["mean", "min", "max"]]

# %% [markdown]
# ## 2. Walk-forward validation

# %%
LAG_FEATURES = ["pm_lag1", "pm_lag2", "pm_mean3", "pm_mean7", "pm_max_lag1", "pm_evening_lag1"]

def make_hgb():
    return HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_leaf_nodes=15,
                                         min_samples_leaf=10, l2_regularization=1.0, random_state=0)

def make_ridge():
    return make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler(),
                         RidgeCV(alphas=np.logspace(-2, 3, 20)))

test_months = pd.period_range("2024-10", "2025-11", freq="M")
preds = []
for mth in test_months:
    start = mth.start_time
    tr = X.index < start
    te = (X.index >= start) & (X.index <= mth.end_time)
    if te.sum() == 0:
        continue
    Xtr, ytr, Xte = X[tr], y[tr], X[te]
    out = pd.DataFrame({"actual": y[te]}, index=X.index[te])
    out["persistence"] = Xte["pm_lag1"]
    clim = ytr.groupby(ytr.index.month).mean()
    out["climatology"] = Xte.index.month.map(clim).values
    out["cams"] = Xte["cams_pm25"]
    out["ridge"] = np.expm1(make_ridge().fit(Xtr, np.log1p(ytr)).predict(Xte))
    out["gbm_no_weather"] = np.expm1(make_hgb().fit(Xtr[LAG_FEATURES + ["doy_sin", "doy_cos", "heating"]], np.log1p(ytr))
                                     .predict(Xte[LAG_FEATURES + ["doy_sin", "doy_cos", "heating"]]))
    out["gbm"] = np.expm1(make_hgb().fit(Xtr, np.log1p(ytr)).predict(Xte))
    out["n_train"] = tr.sum()
    preds.append(out)
P = pd.concat(preds)
P["heating"] = heating_season(P.index)
print(f"test days: {len(P)}  ({P.index.min().date()} – {P.index.max().date()}); training size grew from {P.n_train.min()} to {P.n_train.max()} days")

# %% [markdown]
# ## 3. Results

# %%
MODELS = {"persistence": "① Persistence", "climatology": "② Monthly climatology", "cams": "③ CAMS global model",
          "ridge": "④ Ridge regression", "gbm_no_weather": "⑤ Boosting, no weather", "gbm": "⑥ Boosting + weather (final)"}

def scores(df, col):
    yt, yp = df["actual"], df[col]
    at, ap = yt >= ALERT_LEVEL, yp >= ALERT_LEVEL
    return {"MAE": mean_absolute_error(yt, yp), "RMSE": mean_squared_error(yt, yp) ** .5, "R2": r2_score(yt, yp),
            "alert_precision": precision_score(at, ap, zero_division=0), "alert_recall": recall_score(at, ap, zero_division=0),
            "alert_F1": f1_score(at, ap, zero_division=0)}

res = pd.DataFrame({MODELS[m]: scores(P, m) for m in MODELS}).T
res["skill_vs_persistence_%"] = 100 * (1 - res["MAE"] / res.loc[MODELS["persistence"], "MAE"])
res_heat = pd.DataFrame({MODELS[m]: scores(P[P.heating], m) for m in MODELS}).T
res.round(3).to_csv(TAB / "m01_model_comparison_all_days.csv")
res_heat.round(3).to_csv(TAB / "m02_model_comparison_heating.csv")
print("ALL TEST DAYS"); display(res.round(2))
print("HEATING-SEASON TEST DAYS ONLY"); res_heat.round(2)

# %%
fig, ax = plt.subplots(figsize=(8, 3.4))
order = list(MODELS.values())
vals = res_heat.loc[order, "MAE"]
colors = [GREY] * 5 + [CITY_COLORS["Almaty"]]
bars = ax.barh(order, vals, color=colors, height=.6)
for b_, v in zip(bars, vals):
    ax.text(v + .3, b_.get_y() + b_.get_height() / 2, f"{v:.1f}", va="center", fontsize=9, color=INK2)
ax.invert_yaxis(); ax.set_xlabel("mean absolute error, µg/m³ (lower is better)")
ax.set_title("Next-day forecast error, heating-season test days (walk-forward)")
savefig(fig, "m01_model_mae")

# %%
fig, ax = plt.subplots(figsize=(11, 3.8))
win = P.loc["2024-10-15":"2025-04-15"]
ax.plot(win.index, win["actual"], color=INK, lw=1.6, label="observed")
ax.plot(win.index, win["gbm"], color=CITY_COLORS["Almaty"], lw=1.6, label="boosting forecast (1 day ahead)")
ax.plot(win.index, win["cams"], color=GREY, lw=1.2, ls="--", label="CAMS global model")
ax.axhline(ALERT_LEVEL, color=AQI_COLORS[2], lw=1, ls="--")
ax.text(win.index[2], ALERT_LEVEL + 2, "alert level", color=INK2, fontsize=8)
ax.set_ylabel("daily PM2.5, µg/m³"); ax.legend(loc="upper left", ncol=3)
ax.set_title("Heating season 2024/25: forecast vs observed (never seen in training)")
savefig(fig, "m02_forecast_vs_observed")

# %% [markdown]
# ### Alerts: how many dangerous days are caught?

# %%
at, ap = P["actual"] >= ALERT_LEVEL, P["gbm"] >= ALERT_LEVEL
cm = pd.DataFrame(confusion_matrix(at, ap), index=["observed: no alert", "observed: ALERT"],
                  columns=["forecast: no alert", "forecast: ALERT"])
display(cm)
thr = pd.DataFrame([{"warn if forecast ≥": t,
                     "alert days caught (recall)": recall_score(at, P["gbm"] >= t),
                     "warnings that were right (precision)": precision_score(at, P["gbm"] >= t),
                     "warnings issued": int((P["gbm"] >= t).sum())} for t in [25, 28, 30, 32, 35.5, 40]]).round(2)
thr.to_csv(TAB / "m03_alert_threshold_tradeoff.csv", index=False)
thr

# %% [markdown]
# The warning threshold is a **policy choice** for the Department: warning at a forecast of
# ≈ 30 µg/m³ instead of 35.5 catches more dangerous days at the cost of more false alarms. (These
# figures are computed on the test period, so they describe the trade-off, they are not a tuned score.)

# %% [markdown]
# ## 4. What drives the forecast? (permutation importance)
# Model trained on data before Oct 2024, importance measured on the unseen test period: how much
# does the error grow if one input is shuffled?

# %%
split = pd.Timestamp("2024-10-01")
final = make_hgb().fit(X[X.index < split], np.log1p(y[y.index < split]))
Xte, yte = X[X.index >= split], np.log1p(y[y.index >= split])
pi = permutation_importance(final, Xte, yte, scoring="neg_mean_absolute_error", n_repeats=20, random_state=0)
imp = pd.DataFrame({"importance": pi.importances_mean, "sd": pi.importances_std}, index=X.columns).sort_values("importance")
imp.round(4).to_csv(TAB / "m04_permutation_importance.csv")
top = imp.tail(10)
fig, ax = plt.subplots(figsize=(7, 3.8))
ax.barh(top.index, top["importance"], xerr=top["sd"], color=CITY_COLORS["Almaty"], height=.6,
        error_kw={"ecolor": GREY, "lw": 1})
ax.set_xlabel("increase in MAE (log scale) when the feature is shuffled")
ax.set_title("Top-10 inputs of the boosting model")
savefig(fig, "m03_permutation_importance")

# %% [markdown]
# ## 5. Anomaly detection on the residuals
# Days the model badly *under*-predicts are days when something happened that weather and recent
# history cannot explain (fireworks, fires, dust, unusual emissions).
# Errors grow with the level (a 20 µg/m³ miss is huge in summer, normal in a February smog), so we
# measure the surprise on the **log scale** — `log(observed / forecast)` — and flag days more than
# 2.5 robust standard deviations (MAD-based) above the median (≈ the top 1 % if errors were normal).

# %%
K = 2.5
P["residual"] = P["actual"] - P["gbm"]
lr = np.log(P["actual"] / P["gbm"])
mad = 1.4826 * (lr - lr.median()).abs().median()
P["log_ratio"] = lr
P["anomaly"] = lr > lr.median() + K * mad
anom = P.loc[P["anomaly"], ["actual", "gbm", "residual"]].assign(times_forecast=np.exp(lr[P["anomaly"]])).round(2)
print(f"robust SD of log ratio = {mad:.2f} → {len(anom)} anomalous days out of {len(P)}")
anom

# %%
fig, ax = plt.subplots(figsize=(11, 3))
ax.plot(P.index, np.exp(P["log_ratio"]), color=GREY, lw=1)
ax.scatter(anom.index, anom["times_forecast"], color=AQI_COLORS[3], s=30, zorder=3, label=f"anomaly (> {K} robust SD)")
ax.axhline(1, color=AXIS, lw=1)
ax.axhline(np.exp(lr.median() + K * mad), color=AQI_COLORS[3], lw=1, ls=":")
ax.set_yscale("log"); ax.set_ylabel("observed ÷ forecast (log)"); ax.legend(loc="upper left")
ax.set_title("Days much dirtier than weather and recent history predict")
savefig(fig, "m04_residual_anomalies")

# %% [markdown]
# ## 6. Interpretation and limits
# * **The local model beats every baseline.** Over 396 unseen days (Oct 2024 – Nov 2025) the final
#   model has MAE ≈ 8.0 µg/m³ (R² 0.72) — **18 % better than persistence** — and in the heating
#   season 12.3 vs 15.2 (persistence) and 16.8 µg/m³ (CAMS).
# * **It catches 85 % of alert days** (74 of 87) with 76 % of its warnings correct; the CAMS global
#   model catches only 43 %. Ridge regression is close behind (F1 0.79 vs 0.80), so most of the gain
#   comes from *local data + the right inputs*, the non-linear model adds a smaller improvement.
# * **Weather matters:** removing the weather inputs (model ⑤) raises the heating-season MAE from
#   12.3 to 14.5 µg/m³ and drops alert recall from 85 % to 64 % — the *weather forecast* is the key
#   ingredient of a warning service, not just yesterday's value.
# * **Residual anomalies** flag 6 days that were 2.3–3× dirtier than weather and recent history
#   explain — mostly *outside* the heating season (13 Oct 2024, spring and June 2025). Heating smog is
#   well explained; these off-season episodes point to other sources (dust, fires, waste burning) and
#   are candidates for the Department to investigate. The model also under-predicts the very highest
#   winter peaks, a typical effect of a log-target model trained on only two winters.
# * **Limits:** (1) perfect-weather-forecast assumption → real skill will be lower; (2) only two
#   winters of history; (3) one monitor in the southern foothills — not representative of the lower
#   city; (4) the BLH gap in H1 2024 reduces what the model can learn about mixing height; (5) daily
#   means hide the hourly peaks that matter for outdoor activity.

# %% [markdown]
# ## 7. Export tables for the Power BI dashboard

# %%
DASH = ROOT / "dashboard" / "data"; DASH.mkdir(parents=True, exist_ok=True)
dname = {0: "Mon", 1: "Tue", 2: "Wed", 3: "Thu", 4: "Fri", 5: "Sat", 6: "Sun"}
d = daily.copy()
d["year"] = d["date_local"].dt.year
d["month_name"] = d["date_local"].dt.strftime("%b")
d["weekday_name"] = d["weekday"].map(dname)
d["heating_year"] = np.where(d["date_local"].dt.month >= 7, d["year"].astype(str) + "/" + (d["year"] + 1).astype(str).str[-2:],
                             (d["year"] - 1).astype(str) + "/" + d["year"].astype(str).str[-2:])
d["aqi_order"] = d["aqi_category"].map({l: i for i, l in enumerate(AQI_LABELS)})
d[["city", "date_local", "year", "month", "month_name", "weekday_name", "weekend", "season", "heating_year",
   "in_common_window", "pm25_mean", "pm25_max", "pm25_valid_hours", "aqi_category", "aqi_order", "above_who", "alert_day",
   "temp_mean", "temp_min", "wind_mean", "blh_mean", "rh_mean", "precip_sum", "snow_sum", "pressure_mean", "cams_pm25"]] \
    .to_csv(DASH / "daily_city.csv", index=False)

h = pd.read_csv(PROC / "hourly_clean.csv", parse_dates=["ts_local", "date_local"])
h["season"] = np.where(h["heating_season"], "Heating (15 Oct–15 Apr)", "Non-heating")
hp = (h.groupby(["city", "season", "month", "hour_local"])
        .agg(pm25_mean=("pm25", "mean"), hours=("pm25", "count")).reset_index().round(2))
hp.to_csv(DASH / "hourly_profile.csv", index=False)

f = P.reset_index().rename(columns={"index": "date_local", "date_local": "date_local"})
f = f.rename(columns={f.columns[0]: "date_local"})
f["alert_observed"] = f["actual"] >= ALERT_LEVEL
f["alert_forecast"] = f["gbm"] >= ALERT_LEVEL
f["outcome"] = np.select([f.alert_observed & f.alert_forecast, ~f.alert_observed & f.alert_forecast,
                          f.alert_observed & ~f.alert_forecast], ["hit", "false alarm", "missed alert"], "correct no-alert")
num_cols = f.select_dtypes("number").columns
f[num_cols] = f[num_cols].round(2)
f.to_csv(DASH / "forecast_almaty.csv", index=False)

m = res.reset_index().rename(columns={"index": "model"})
m["subset"] = "all test days"
mh = res_heat.reset_index().rename(columns={"index": "model"})
mh["subset"] = "heating season"
pd.concat([m, mh]).round(3).to_csv(DASH / "model_metrics.csv", index=False)
pd.read_csv(PROC / "wrangling_log.csv").to_csv(DASH / "wrangling_log.csv", index=False)
print("exported:", sorted(p.name for p in DASH.glob("*.csv")))
