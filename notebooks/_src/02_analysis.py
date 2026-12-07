# %% [markdown]
# # 02 · Analysis — how bad, when, and why?
#
# Questions for the Almaty Department of Ecology:
# 1. **How polluted is Almaty**, and how does it compare with neighbouring capitals measured by identical monitors?
# 2. **When** do dangerous days happen (season, month, hour, weekday)?
# 3. **Which weather conditions** go together with dangerous days (temperature, wind, mixing height)?
# 4. Are the differences **statistically real**, and how big are they once we control for other factors?
# 5. Is the free global model (CAMS) good enough to warn residents — or do we need a local model?
#
# Thresholds used for 24-hour mean PM2.5: **WHO guideline 15 µg/m³**; **US EPA AQI** categories
# (Good ≤ 9, Moderate ≤ 35.4, Unhealthy for sensitive groups ≤ 55.4, Unhealthy or worse > 55.4).
# An **alert day** = daily mean ≥ 35.5 µg/m³.

# %%
import sys
from pathlib import Path
sys.path.insert(0, str(Path("..").resolve() / "src"))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
from scipy import stats
import statsmodels.formula.api as smf
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.multitest import multipletests
from style import *

apply_style()
pd.set_option("display.width", 160)
TAB = ROOT / "outputs" / "tables"; TAB.mkdir(parents=True, exist_ok=True)

daily = pd.read_csv(PROC / "daily_clean.csv", parse_dates=["date_local"])
hourly = pd.read_csv(PROC / "hourly_clean.csv", parse_dates=["ts_utc", "ts_local", "date_local"])
alm = daily[daily["city"].eq("Almaty")].set_index("date_local").sort_index()
print(daily.shape, hourly.shape, "| Almaty days with valid mean:", alm["pm25_mean"].notna().sum())

# %% [markdown]
# ## Q1 · How polluted is Almaty compared with its neighbours?
# Fair comparison = the **common window** (1 Sep 2023 – 3 Mar 2025) when all four monitors report.

# %%
cw = daily[daily["in_common_window"] & daily["pm25_mean"].notna()]
q1 = cw.groupby("city").agg(
    valid_days=("pm25_mean", "size"),
    mean=("pm25_mean", "mean"),
    median=("pm25_mean", "median"),
    p90=("pm25_mean", lambda s: s.quantile(.9)),
    max=("pm25_mean", "max"),
    pct_days_above_WHO=("above_who", "mean"),
    pct_alert_days=("alert_day", "mean"),
).reindex(CITIES)
q1[["pct_days_above_WHO", "pct_alert_days"]] *= 100
q1["times_WHO_guideline_(mean)"] = q1["mean"] / WHO_24H
q1 = q1.round(1)
q1.to_csv(TAB / "q1_city_summary.csv")
q1

# %%
share = (cw.groupby("city")["aqi_category"].value_counts(normalize=True)
           .unstack().reindex(index=CITIES, columns=AQI_LABELS).fillna(0) * 100)
fig, ax = plt.subplots(figsize=(9, 3.2))
left = np.zeros(len(share))
for lab, col in zip(AQI_LABELS, AQI_COLORS):
    vals = share[lab].values
    ax.barh(share.index, vals, left=left, color=col, edgecolor=SURFACE, linewidth=2, label=lab, height=.6)
    for i, (v, l) in enumerate(zip(vals, left)):
        if v >= 7:
            ax.text(l + v / 2, i, f"{v:.0f}%", ha="center", va="center", fontsize=9,
                    color=INK if col == "#fab219" else "white")
    left += vals
ax.invert_yaxis(); ax.set_xlim(0, 100); ax.grid(False)
ax.set_xlabel("% of valid days (1 Sep 2023 – 3 Mar 2025)")
ax.set_title("Share of days by air-quality category (24-h PM2.5, US EPA AQI)")
ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(.5, -.25))
savefig(fig, "a01_aqi_share_by_city")

# %% [markdown]
# **Is the difference between cities real?** Daily PM2.5 is strongly right-skewed (not normal), so we
# use the rank-based **Kruskal–Wallis** test, then pairwise **Mann–Whitney U** tests Almaty vs each
# city with Holm correction for multiple comparisons.

# %%
groups = [cw.loc[cw["city"].eq(c), "pm25_mean"] for c in CITIES]
H, p_kw = stats.kruskal(*groups)
print(f"Kruskal–Wallis H = {H:.1f}, p = {p_kw:.2e}")
rows = []
for c in CITIES[1:]:
    u, p = stats.mannwhitneyu(groups[0], cw.loc[cw["city"].eq(c), "pm25_mean"], alternative="two-sided")
    rows.append({"comparison": f"Almaty vs {c}", "median_Almaty": groups[0].median(),
                 f"median_other": cw.loc[cw['city'].eq(c), 'pm25_mean'].median(), "U": u, "p_raw": p})
pw = pd.DataFrame(rows)
pw["p_holm"] = multipletests(pw["p_raw"], method="holm")[1]
pw[["p_raw", "p_holm"]] = pw[["p_raw", "p_holm"]].map(lambda v: f"{v:.1e}")
pw.round(2)

# %% [markdown]
# **Reading Q1.** In the common window Almaty's mean is **≈ 29 µg/m³ — about 1.9× the WHO 24-h
# guideline**; 57 % of days exceed WHO and **28 % of days reach the alert level**. Tashkent and
# Dushanbe are clearly worse (dust + heating) and Almaty is significantly cleaner than both
# (Holm-corrected p ≪ 0.001). Bishkek's median looks lowest, but its monitor had the worst coverage
# (only 230 valid days, with many winter days missing), so **we do not rank Bishkek**.
# *What this does not show:* one monitor per city is not a city-wide average — Almaty's monitor is in
# the central-east part of the city; the northern "lower" districts near the ring road are often worse.

# %% [markdown]
# ## Q2 · When are the dangerous days?

# %%
roll = alm["pm25_mean"].rolling(7, center=True, min_periods=4).mean()
fig, ax = plt.subplots(figsize=(11, 3.6))
for start, end in [("2023-10-15", "2024-04-15"), ("2024-10-15", "2025-04-15"), ("2025-10-15", "2025-11-14")]:
    ax.axvspan(pd.Timestamp(start), pd.Timestamp(end), color="#f0efec", zorder=0)
ax.plot(alm.index, alm["pm25_mean"], color=SEQ_BLUE[1], lw=1, label="daily mean")
ax.plot(roll.index, roll, color=CITY_COLORS["Almaty"], lw=2, label="7-day average")
ax.axhline(ALERT_LEVEL, color=AQI_COLORS[2], lw=1, ls="--")
ax.axhline(WHO_24H, color=GREY, lw=1, ls=":")
ax.text(alm.index[3], ALERT_LEVEL + 3, "alert level 35.5", color=INK2, fontsize=8)
ax.text(alm.index[3], WHO_24H + 3, "WHO 15", color=INK2, fontsize=8)
ax.text(pd.Timestamp("2024-01-10"), 140, "heating season", color=INK2, fontsize=9, ha="center")
ax.set_ylabel("PM2.5, µg/m³"); ax.legend(loc="upper right")
ax.set_title("Almaty: daily PM2.5, Sep 2023 – Nov 2025 (shaded = heating season)")
savefig(fig, "a02_almaty_timeseries")

# %%
heat = alm.dropna(subset=["pm25_mean"]).groupby("season").agg(
    days=("pm25_mean", "size"), mean=("pm25_mean", "mean"), median=("pm25_mean", "median"),
    p90=("pm25_mean", lambda s: s.quantile(.9)), alert_days=("alert_day", "sum"),
    pct_alert=("alert_day", "mean"), mean_temp=("temp_mean", "mean"), mean_wind=("wind_mean", "mean"))
heat["pct_alert"] *= 100
heat.round(1).to_csv(TAB / "q2_heating_vs_nonheating.csv")
heat.round(1)

# %%
alerts_in_heating = alm.loc[alm["alert_day"], "heating_season"].mean()
print(f"{alerts_in_heating:.0%} of all Almaty alert days fall inside the heating season")

# %% [markdown]
# ### Pivot table: month × hour of day (Almaty, local time)

# %%
ha = hourly[hourly["city"].eq("Almaty")]
pivot = ha.pivot_table(index="month", columns="hour_local", values="pm25", aggfunc="mean")
pivot.round(0).astype("Int64").to_csv(TAB / "q2_pivot_month_hour.csv")
fig, ax = plt.subplots(figsize=(11, 4))
cmap = mcolors.LinearSegmentedColormap.from_list("seq", SEQ_BLUE)
im = ax.imshow(pivot.values, aspect="auto", cmap=cmap)
ax.set_yticks(range(12), ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
ax.set_xticks(range(0, 24, 2), [f"{h:02d}" for h in range(0, 24, 2)])
ax.set_xlabel("hour of day (Almaty local time)"); ax.grid(False)
for (i, j), v in np.ndenumerate(pivot.values):
    if j % 2 == 0:
        ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7, color="white" if v > 45 else INK2)
fig.colorbar(im, ax=ax, pad=.01).set_label("mean PM2.5, µg/m³")
ax.set_title("Almaty monitor: December–February middays are the danger zone")
savefig(fig, "a03_pivot_month_hour")

# %%
prof = (hourly[hourly["heating_season"]].groupby(["city", "hour_local"])["pm25"].mean().unstack(0)[CITIES])
fig, ax = plt.subplots(figsize=(8, 3.4))
for c in CITIES:
    ax.plot(prof.index, prof[c], color=CITY_COLORS[c], label=c)
    ax.text(23.3, prof[c].iloc[-1], c, color=INK2, fontsize=8, va="center")
ax.set_xlim(0, 25.5); ax.set_xticks(range(0, 24, 3))
ax.set_xlabel("hour of day (local time)"); ax.set_ylabel("mean PM2.5, µg/m³")
ax.set_title("Heating season: average daily cycle by city")
ax.legend(ncol=4, loc="upper center")
savefig(fig, "a04_diurnal_by_city")

# %% [markdown]
# **Reading Q2.** In Almaty **every** alert day in the period was a heating-season day, and 40 % of
# heating-season days were alert days (mean 38 vs 12 µg/m³ outside the season).
#
# **A surprise in the daily cycle.** Flat Tashkent shows the textbook pattern — highest late evening
# and night, lowest in the afternoon when the mixing layer is deepest. Almaty's monitor does the
# opposite: in winter it climbs from ~09:00, **peaks 12:00–17:00** and is cleanest before dawn.
# We first suspected a time-zone error, but the New-Year fireworks test (notebook 01) shows the
# time stamps are right. The next cell tests an explanation: Almaty's **mountain–valley wind**.

# %%
hh = hourly[hourly["city"].eq("Almaty") & hourly["heating_season"]].dropna(subset=["pm25", "wind_direction_10m"]).copy()
sectors = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
hh["wind_from"] = pd.cut((hh["wind_direction_10m"] + 22.5) % 360, np.arange(0, 361, 45),
                         labels=sectors, include_lowest=True)
by_sector = hh.groupby("wind_from", observed=False).agg(hours=("pm25", "size"), mean_pm25=("pm25", "mean")).round(1)
hh["northerly"] = hh["wind_from"].isin(["NW", "N", "NE"])
by_hour = hh.groupby("hour_local").agg(mean_pm25=("pm25", "mean"), pct_northerly=("northerly", "mean"))
by_hour["pct_northerly"] *= 100
r_hour = by_hour["mean_pm25"].corr(by_hour["pct_northerly"])
by_sector.to_csv(TAB / "q2_pm_by_wind_sector.csv")

fig, axes = plt.subplots(2, 1, figsize=(8, 4.6), sharex=True, gridspec_kw={"height_ratios": [1.4, 1]})
axes[0].plot(by_hour.index, by_hour["mean_pm25"], color=CITY_COLORS["Almaty"])
axes[0].set_ylabel("mean PM2.5, µg/m³")
axes[0].set_title("Almaty, heating season: PM2.5 peaks when the wind turns northerly (uphill)")
axes[1].bar(by_hour.index, by_hour["pct_northerly"], color=SEQ_BLUE[2], width=.8)
axes[1].set_ylabel("% hours wind\nfrom N/NE/NW"); axes[1].set_xlabel("hour of day (local time)")
axes[1].set_xticks(range(0, 24, 3))
savefig(fig, "a10_valley_breeze")
print(f"correlation across the 24 hours between PM2.5 and share of northerly wind: r = {r_hour:.2f}")
by_sector

# %% [markdown]
# The monitor stands in the **southern foothill part of the city (~900 m)**. By day the sun heats the
# slopes and the wind blows **from the north, uphill**, carrying smoke that collected overnight in the
# lower, northern districts up to the monitor; at night cold air drains down from the mountains
# (easterly/south-easterly flow) and ventilates the foothills. Hourly PM2.5 averages **≈ 50 µg/m³ with
# northerly (N/NW) wind vs ≈ 29 with south/south-easterly wind**, and the daily PM2.5 curve follows the
# share of northerly-wind hours closely (r = 0.70 across the 24 hours).
# **For the alert service:** at this monitor the risky hours are midday–afternoon, while the lower
# city probably suffers most in the evening and night — **one monitor is not enough for the whole city**.
# *What this does not show:* the source split (coal vs traffic) — we have no chemical-composition data;
# and ERA5 wind is a coarse grid average, so the breeze mechanism is supported, not proven.

# %%
wk = alm[alm["heating_season"]].dropna(subset=["pm25_mean"]).groupby("weekend")["pm25_mean"].agg(["size", "mean", "median"])
wk.index = wk.index.map({False: "weekday", True: "weekend"})
u, p_wk = stats.mannwhitneyu(alm.loc[alm.heating_season & ~alm.weekend, "pm25_mean"].dropna(),
                             alm.loc[alm.heating_season & alm.weekend, "pm25_mean"].dropna())
print(f"Heating season, weekday vs weekend: Mann–Whitney p = {p_wk:.3f}")
wk.round(1)

# %% [markdown]
# Weekends are not significantly cleaner — so the winter problem is not mainly commuter traffic
# (which drops at weekends) but **heating, which runs every day**.

# %% [markdown]
# ## Q3 · Which weather goes with dangerous days?
# ### Correlation (Almaty, daily)
# We use **Spearman** rank correlation (robust to skew and outliers, captures monotonic non-linear links).

# %%
wcols = {"temp_mean": "temperature", "temp_min": "min temperature", "wind_mean": "wind speed",
         "blh_mean": "mixing height (BLH)", "rh_mean": "humidity", "precip_sum": "precipitation",
         "snow_sum": "snowfall", "pressure_mean": "pressure", "cloud_mean": "cloud cover"}
cdat = alm[["pm25_mean"] + list(wcols)].rename(columns={"pm25_mean": "PM2.5", **wcols})
corr = cdat.corr(method="spearman")
corr.round(2).to_csv(TAB / "q3_spearman_corr.csv")
fig, ax = plt.subplots(figsize=(7.5, 6))
div = mcolors.LinearSegmentedColormap.from_list("div", ["#d03b3b", "#f0efec", "#2a78d6"])
im = ax.imshow(corr.values, cmap=div, vmin=-1, vmax=1)
ax.set_xticks(range(len(corr)), corr.columns, rotation=45, ha="right")
ax.set_yticks(range(len(corr)), corr.columns); ax.grid(False)
for (i, j), v in np.ndenumerate(corr.values):
    ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8, color=INK if abs(v) < .6 else "white")
fig.colorbar(im, ax=ax, shrink=.8).set_label("Spearman ρ")
ax.set_title("Almaty: Spearman correlation, daily values")
savefig(fig, "a05_correlation_matrix")
corr["PM2.5"].drop("PM2.5").sort_values().round(2).to_frame("ρ with PM2.5")

# %%
fig, axes = plt.subplots(1, 3, figsize=(12, 3.6), sharey=True)
d = alm.dropna(subset=["pm25_mean"])
for ax, (col, lab) in zip(axes, [("temp_mean", "daily mean temperature, °C"),
                                 ("wind_mean", "daily mean wind speed, m/s"),
                                 ("blh_mean", "daily mean mixing height, m")]):
    for hs, colr, name in [(False, AQI_COLORS[0], "non-heating"), (True, CITY_COLORS["Almaty"], "heating season")]:
        s = d[d["heating_season"] == hs]
        ax.scatter(s[col], s["pm25_mean"], s=10, alpha=.55, color=colr, edgecolor="none", label=name)
    ax.set_yscale("log"); ax.set_xlabel(lab)
    ax.axhline(ALERT_LEVEL, color=AQI_COLORS[2], lw=1, ls="--")
    if col == "blh_mean":
        ax.set_xscale("log")
axes[0].set_ylabel("PM2.5, µg/m³ (log)")
axes[0].legend(loc="upper right")
fig.suptitle("Cold, calm days with a shallow mixing layer carry the highest PM2.5", x=.01, ha="left",
             fontweight="bold", fontsize=12)
savefig(fig, "a06_weather_scatter")

# %% [markdown]
# ### Group-by / pivot: temperature × wind
# Correlations are one variable at a time. The pivot shows the **combination** — how often a day
# becomes an alert day for each temperature and wind band.

# %%
d = alm.dropna(subset=["pm25_mean"]).copy()
d["temp_band"] = pd.cut(d["temp_mean"], [-40, -10, -5, 0, 5, 15, 45],
                        labels=["< −10", "−10…−5", "−5…0", "0…5", "5…15", "> 15"])
d["wind_band"] = pd.cut(d["wind_mean"], [0, 1, 1.5, 2, 20], labels=["< 1 m/s", "1–1.5", "1.5–2", "> 2 m/s"])
pv_mean = d.pivot_table(index="temp_band", columns="wind_band", values="pm25_mean", aggfunc="mean", observed=False)
pv_alert = d.pivot_table(index="temp_band", columns="wind_band", values="alert_day", aggfunc="mean", observed=False) * 100
pv_n = d.pivot_table(index="temp_band", columns="wind_band", values="pm25_mean", aggfunc="size", observed=False)
pv_mean.round(0).to_csv(TAB / "q3_pivot_temp_wind_mean.csv")
print("days per cell:"); display(pv_n)
print("% alert days:"); display(pv_alert.round(0))
pv_mean.round(0)

# %%
fig, ax = plt.subplots(figsize=(7, 4))
vals = pv_alert.where(pv_n >= 5)
im = ax.imshow(vals.values, cmap=cmap, vmin=0, vmax=100, aspect="auto")
ax.set_xticks(range(vals.shape[1]), vals.columns); ax.set_yticks(range(vals.shape[0]), vals.index)
ax.set_xlabel("daily mean wind speed"); ax.set_ylabel("daily mean temperature, °C"); ax.grid(False)
for (i, j), v in np.ndenumerate(vals.values):
    n = pv_n.values[i, j]
    txt = "n<5" if np.isnan(v) else f"{v:.0f}%\n(n={n})"
    ax.text(j, i, txt, ha="center", va="center", fontsize=8, color="white" if (not np.isnan(v) and v > 55) else INK2)
fig.colorbar(im, ax=ax, pad=.02).set_label("% of days that are alert days")
ax.set_title("Chance of an alert day by temperature and wind (Almaty)")
savefig(fig, "a07_pivot_temp_wind_alert")

# %% [markdown]
# **Reading Q3.** The strongest single signals are **mixing height (ρ = −0.71)** and **temperature
# (ρ ≈ −0.70)**; wind is weaker (ρ = −0.30). Humidity and pressure are positive: winter anticyclones
# bring high pressure, damp still air and inversions. In the pivot, below −5 °C most days are alert
# days (70–100 % in most cells, highest when calm); between +5 and +15 °C only 0–14 % are, and
# above +15 °C none are.
# *What correlation does not show:* cause and effect, and it cannot separate drivers that move
# together — cold days are also low-mixing, heating-heavy days (see the temperature–BLH cell in the
# matrix). Some pivot cells hold fewer than 10 days, so single cells should not be over-read.
# The regression below separates the drivers.

# %% [markdown]
# ## Q4 · Statistical tests and regression
# ### Test 1 — heating vs non-heating season (Almaty)
# H0: daily PM2.5 has the same distribution in both seasons. Welch's t-test on **log** PM2.5 (log makes
# the skewed data close to normal; Welch does not assume equal variances) + Mann–Whitney as a
# rank-based check. Daily values are autocorrelated (today looks like yesterday), which makes
# p-values too optimistic, so we repeat the test on **weekly means** (far less dependent).

# %%
h = np.log(alm.loc[alm.heating_season, "pm25_mean"].dropna())
n = np.log(alm.loc[~alm.heating_season, "pm25_mean"].dropna())
t, p_t = stats.ttest_ind(h, n, equal_var=False)
u, p_u = stats.mannwhitneyu(h, n)
ratio = np.exp(h.mean() - n.mean())
rng = np.random.default_rng(42)
boot = [np.exp(rng.choice(h, len(h)).mean() - rng.choice(n, len(n)).mean()) for _ in range(2000)]
weekly = alm[["pm25_mean"]].resample("W").mean().dropna()
weekly["heat"] = heating_season(weekly.index)
tw, p_w = stats.ttest_ind(np.log(weekly.loc[weekly.heat, "pm25_mean"]), np.log(weekly.loc[~weekly.heat, "pm25_mean"]), equal_var=False)
print(f"days: heating n={len(h)}, non-heating n={len(n)}")
print(f"Welch t = {t:.1f}, p = {p_t:.1e} | Mann–Whitney p = {p_u:.1e}")
print(f"Weekly means: Welch t = {tw:.1f}, p = {p_w:.1e} (n = {len(weekly)} weeks)")
print(f"Geometric-mean ratio heating / non-heating = {ratio:.2f}  (95% bootstrap CI {np.percentile(boot, 2.5):.2f}–{np.percentile(boot, 97.5):.2f})")

# %% [markdown]
# ### Test 2 — are calm days more likely to be alert days? (chi-square, heating season only)
# Restricting to the heating season removes the seasonal confounder. Calm = daily mean wind < 1.5 m/s.

# %%
hs = alm[alm.heating_season].dropna(subset=["pm25_mean"]).copy()
hs["calm"] = np.where(hs["wind_mean"] < 1.5, "calm (<1.5 m/s)", "windy (≥1.5 m/s)")
hs["alert"] = np.where(hs["alert_day"], "alert day", "no alert")
ct = pd.crosstab(hs["calm"], hs["alert"])
chi2, p_chi, dof, expected = stats.chi2_contingency(ct)
cramers_v = np.sqrt(chi2 / (ct.values.sum() * (min(ct.shape) - 1)))
risk = ct["alert day"] / ct.sum(axis=1)
display(ct)
print(f"chi2 = {chi2:.1f}, dof = {dof}, p = {p_chi:.1e}, Cramér's V = {cramers_v:.2f}")
print(f"P(alert | calm) = {risk.iloc[0]:.0%}  vs  P(alert | windy) = {risk.iloc[1]:.0%}  → relative risk {risk.iloc[0] / risk.iloc[1]:.1f}×")
print("smallest expected count:", expected.min().round(1), "(chi-square needs ≥ 5 → OK)")

# %% [markdown]
# ### Multiple regression — which weather factors matter *together*?
# Model: `log(PM2.5) = b0 + b1·temperature + b2·wind + b3·humidity + b4·rain/snow day + b5·heating + b6·weekend`
#
# * log target → each coefficient reads as a **% change** in PM2.5: `100·(e^b − 1)`;
# * standard errors are **Newey–West (HAC, 7 lags)** because residuals are autocorrelated;
# * Model B adds log mixing height on the days where it exists (BLH gap in H1 2024).

# %%
m = alm.dropna(subset=["pm25_mean"]).copy()
m["log_pm"] = np.log(m["pm25_mean"])
m["wet_day"] = ((m["precip_sum"] >= 1) | (m["snow_sum"] > 0.5)).astype(int)
m["heating"] = m["heating_season"].astype(int)
m["weekend_i"] = m["weekend"].astype(int)
fA = "log_pm ~ temp_mean + wind_mean + rh_mean + wet_day + heating + weekend_i"
modA = smf.ols(fA, data=m).fit(cov_type="HAC", cov_kwds={"maxlags": 7})
mB = m.dropna(subset=["blh_mean"]).copy(); mB["log_blh"] = np.log(mB["blh_mean"])
modB = smf.ols(fA + " + log_blh", data=mB).fit(cov_type="HAC", cov_kwds={"maxlags": 7})
print(modA.summary().tables[1])
print(f"Model A: n = {int(modA.nobs)}, R² = {modA.rsquared:.2f} | Model B: n = {int(modB.nobs)}, R² = {modB.rsquared:.2f}")

# %%
def effect_table(mod, steps):
    rows = []
    for var, (step, label) in steps.items():
        b, (lo, hi) = mod.params[var], mod.conf_int().loc[var]
        ends = sorted([100 * (np.exp(lo * step) - 1), 100 * (np.exp(hi * step) - 1)])
        rows.append({"factor": label, "effect_%": 100 * (np.exp(b * step) - 1),
                     "CI_low_%": ends[0], "CI_high_%": ends[1], "p_value": mod.pvalues[var]})
    return pd.DataFrame(rows).round(3)

steps = {"temp_mean": (-5, "5 °C colder"), "wind_mean": (1, "+1 m/s wind"), "rh_mean": (10, "+10 % humidity"),
         "wet_day": (1, "rain/snow day"), "heating": (1, "heating season"), "weekend_i": (1, "weekend")}
eff = effect_table(modA, steps)
effB = effect_table(modB, {**steps, "log_blh": (np.log(2), "mixing height ×2")})
eff.to_csv(TAB / "q4_regression_effects_modelA.csv", index=False)
effB.to_csv(TAB / "q4_regression_effects_modelB.csv", index=False)
display(eff)
effB

# %% [markdown]
# ### Checking the regression's assumptions

# %%
X = m[["temp_mean", "wind_mean", "rh_mean", "wet_day", "heating", "weekend_i"]].assign(const=1)
vif = pd.Series([variance_inflation_factor(X.values, i) for i in range(X.shape[1] - 1)], index=X.columns[:-1])
print("VIF (> 5 would signal problematic collinearity):"); print(vif.round(2).to_string())
from statsmodels.stats.stattools import durbin_watson
print(f"Durbin–Watson = {durbin_watson(modA.resid):.2f} (2 = no autocorrelation; < 2 → positive → HAC errors used)")
fig, axes = plt.subplots(1, 2, figsize=(10, 3.4))
axes[0].scatter(modA.fittedvalues, modA.resid, s=8, alpha=.5, color=CITY_COLORS["Almaty"], edgecolor="none")
axes[0].axhline(0, color=GREY, lw=1); axes[0].set_xlabel("fitted log PM2.5"); axes[0].set_ylabel("residual")
axes[0].set_title("Residuals vs fitted")
stats.probplot(modA.resid, dist="norm", plot=axes[1])
axes[1].get_lines()[0].set(markersize=3, color=CITY_COLORS["Almaty"], alpha=.6)
axes[1].get_lines()[1].set(color=GREY)
axes[1].set_title("Normal Q–Q plot of residuals")
savefig(fig, "a08_regression_diagnostics")

# %% [markdown]
# **Reading Q4.**
# * **Season:** heating-season days have a **2.6× higher geometric mean** (95 % CI 2.4–2.8); the result
#   survives the stricter weekly-means test (p ≈ 1e-22), so it is not an artefact of autocorrelation.
# * **Wind alone is a weak signal:** in winter, calm days are alert days 44 % of the time vs 32 % for
#   windier days — significant (p = 0.04) but small (Cramér's V = 0.10, relative risk 1.4×).
# * **Regression (Model A, R² = 0.61):** holding the other factors fixed, **5 °C colder → +23 %**
#   PM2.5 (95 % CI +18…+29 %), **+1 m/s wind → −10 %**, a **rain/snow day → −27 %** (wash-out), and the
#   heating season adds **+36 %** on top of temperature (emissions, not only weather). Weekend: no effect.
# * **Model B** adds mixing height: doubling it cuts PM2.5 by **13 %**, the temperature effect shrinks
#   (+16 %) and wind becomes non-significant — i.e. cold and wind act largely **through the depth of
#   the mixing layer**: a shallow, inverted layer traps the smoke.
# * **Checks / limits:** residuals are roughly normal on the log scale; VIF for temperature is ≈ 5
#   (borderline collinearity with season, so read its coefficient together with the heating term);
#   Durbin–Watson 1.1 → autocorrelation handled with HAC errors. Weather explains ~60 % of the
#   variation, not all of it (emissions, holidays, fireworks and dust are not in the model). This is an
#   association model, not a causal one.

# %% [markdown]
# ## Q5 · Is the global CAMS model good enough to warn residents?

# %%
c = alm.dropna(subset=["pm25_mean", "cams_pm25"])
bias = (c["cams_pm25"] - c["pm25_mean"])
r = c[["pm25_mean", "cams_pm25"]].corr().iloc[0, 1]
alerts = c["alert_day"]
cams_alert = c["cams_pm25"] >= ALERT_LEVEL
recall = (cams_alert & alerts).sum() / alerts.sum()
precision = (cams_alert & alerts).sum() / max(cams_alert.sum(), 1)
cams_tab = pd.DataFrame({
    "mean observed": c.groupby("season")["pm25_mean"].mean(),
    "mean CAMS": c.groupby("season")["cams_pm25"].mean(),
    "mean bias (CAMS − obs)": bias.groupby(c["season"]).mean(),
    "MAE": bias.abs().groupby(c["season"]).mean(),
}).round(1)
cams_tab.to_csv(TAB / "q5_cams_vs_observed.csv")
print(f"correlation r = {r:.2f} | alert days observed = {alerts.sum()} | caught by CAMS = {(cams_alert & alerts).sum()}"
      f" (recall {recall:.0%}, precision {precision:.0%})")
cams_tab

# %%
fig, ax = plt.subplots(figsize=(5.5, 5))
for hs_, colr, name in [(False, AQI_COLORS[0], "non-heating"), (True, CITY_COLORS["Almaty"], "heating season")]:
    s = c[c.heating_season == hs_]
    ax.scatter(s["pm25_mean"], s["cams_pm25"], s=10, alpha=.55, color=colr, edgecolor="none", label=name)
lim = [0, 150]
ax.plot(lim, lim, color=GREY, lw=1); ax.set_xlim(lim); ax.set_ylim(lim)
ax.text(120, 128, "perfect agreement", rotation=45, color=INK2, fontsize=8, ha="center")
ax.axvline(ALERT_LEVEL, color=AQI_COLORS[2], lw=1, ls="--"); ax.axhline(ALERT_LEVEL, color=AQI_COLORS[2], lw=1, ls="--")
ax.set_xlabel("observed daily PM2.5 (U.S. embassy monitor)"); ax.set_ylabel("CAMS model daily PM2.5")
ax.set_title("CAMS misses Almaty's winter peaks"); ax.legend(loc="upper left")
savefig(fig, "a09_cams_vs_observed")

# %% [markdown]
# **Reading Q5.** CAMS follows the season (r = 0.68) but **underestimates winter days by ≈ 12 µg/m³ on
# average** and catches only **1 in 4 alert days** (recall 25 %) — a ~40 km global model cannot resolve
# Almaty's local inversion and heating emissions. Residents who rely on a generic forecast app built on such models would get
# too few warnings. → Notebook 03 builds and validates a **local next-day forecast**.
