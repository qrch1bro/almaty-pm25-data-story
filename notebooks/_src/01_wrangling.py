# %% [markdown]
# # 01 · Data wrangling — from raw sensor files to an analysis-ready table
#
# **Project:** *When is Almaty's air dangerous, and can we warn residents a day ahead?*
# **Audience:** Almaty city Department of Ecology & Environment and a residents' air-alert service.
#
# | # | Source | What we take | Format | Licence |
# |---|---|---|---|---|
# | 1 | **OpenAQ open-data archive** (AWS S3, `openaq-data-archive`) | hourly PM2.5 from U.S. Department of State reference monitors (BAM) in Almaty, Bishkek, Tashkent, Dushanbe | one gzip CSV per station per day (3,048 files) | OpenAQ: data redistributed under the provider's terms; U.S. Government (State Dept / AirNow) data are public domain |
# | 2 | **Open-Meteo Historical Weather API** (ERA5 / ERA5-Land reanalysis) | hourly temperature, humidity, wind, precipitation, pressure, boundary-layer height | JSON | CC BY 4.0 |
# | 3 | **Open-Meteo Air-Quality API** (Copernicus CAMS global model) | hourly *modelled* PM2.5 at the same points | JSON | CC BY 4.0 (contains modified Copernicus data) |
#
# **Join key:** `city` + hour in UTC → later aggregated to `city` + local calendar day.
#
# Raw files are produced by `src/download_data.py` and are never modified. Every fix below is
# logged into `data/processed/wrangling_log.csv`.

# %%
import sys, json, glob
from pathlib import Path
sys.path.insert(0, str(Path("..").resolve() / "src"))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from style import *

apply_style()
pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 30)

LOG = []
def log(step, city, n, note):
    LOG.append({"step": step, "city": city, "rows_affected": int(n), "note": note})

# %% [markdown]
# ## 1. Load the raw files *as text*
# We read every column as a string first, so nothing is silently converted.

# %%
files = sorted(glob.glob(str(RAW / "openaq" / "*" / "*.csv.gz")))
frames = []
for f in files:
    d = pd.read_csv(f, dtype=str)
    d["source_folder"] = Path(f).parent.name
    frames.append(d)
raw = pd.concat(frames, ignore_index=True)
raw["city"] = raw["source_folder"].str.split("_").str[0].str.title()
print(f"{len(files):,} daily files  ->  {len(raw):,} raw rows")
raw.head()

# %%
raw.groupby(["city", "location_id", "location", "parameter", "units"]).size().rename("rows").to_frame()

# %% [markdown]
# **What is wrong already at first glance**
# * Tashkent's files mix **two pollutants** (PM2.5 in µg/m³ and ozone in ppm) — different units in one column.
# * Bishkek is published **twice** (location ids 8827 and 8225) — duplicate feeds of one monitor.
# * Tashkent's station **changed its name** during the period (two `location` strings, one id).

# %% [markdown]
# ## 2. Keep only PM2.5 and fix data types

# %%
is_pm = raw["parameter"].eq("pm25")
log("1 keep PM2.5 only", "Tashkent", (~is_pm).sum(), "ozone rows (ppm) removed; mixed units in one column")
pm = raw[is_pm].copy()
pm["value"] = pd.to_numeric(pm["value"], errors="coerce")
pm["location_id"] = pm["location_id"].astype(int)
print("non-numeric values:", pm["value"].isna().sum())
pm.groupby("source_folder")["value"].describe(percentiles=[.01, .5, .99]).round(1)

# %% [markdown]
# ## 3. Impossible values
# * **−999** is a "no data" code (instrument offline). Averaging it would destroy every statistic
#   (look at the mean of Bishkek-8225 and Tashkent above: negative!). → set to missing.
# * Small negatives (−1 … −4 µg/m³) come from the beta-attenuation monitor's noise around zero.
#   They are within the instrument's uncertainty, so they are set to **0**, not dropped
#   (dropping them would bias clean-air hours upward).

# %%
sentinel = pm["value"] <= -900
for c, n in pm[sentinel].groupby("city").size().items():
    log("2 sentinel -999 -> NaN", c, n, "instrument 'no data' code")
pm.loc[sentinel, "value"] = np.nan

small_neg = pm["value"].between(-10, 0, inclusive="left")
for c, n in pm[small_neg].groupby("city").size().items():
    log("3 small negatives -> 0", c, n, "BAM noise around zero")
pm.loc[small_neg, "value"] = 0
print("sentinels:", sentinel.sum(), " small negatives:", small_neg.sum())

# %% [markdown]
# ## 4. A hidden problem: corrupted readings in the Bishkek feed
# U.S.-embassy BAM monitors report **whole numbers** (1 µg/m³ resolution). Almaty, Tashkent and
# Dushanbe never report decimals. Bishkek does — in one third of its hours — and those decimal
# readings are tiny (median ≈ 1 µg/m³) even in mid-winter smog, interleaved with normal values
# (e.g. *3 → 246 → 1.2 → 118*). This is physically impossible for hourly PM2.5 and is not a
# unit factor either, so these readings are treated as **invalid**.

# %%
pm["is_decimal"] = pm["value"].notna() & (pm["value"] % 1 != 0)
dec_tab = (pm.groupby(["city", "is_decimal"])["value"]
             .agg(["count", "median", "mean"]).round(1))
dec_tab

# %%
fig, ax = plt.subplots(figsize=(8, 3.2))
b = pm[pm["city"].eq("Bishkek") & pm["value"].between(0.01, 300)]
bins = np.logspace(-1, 2.5, 50)
ax.hist(b.loc[~b.is_decimal, "value"], bins=bins, color=CITY_COLORS["Bishkek"], alpha=.85, label="whole-number readings")
ax.hist(b.loc[b.is_decimal, "value"], bins=bins, color=GREY, alpha=.85, label="decimal readings (invalid)")
ax.set_xscale("log"); ax.set_xlabel("hourly PM2.5, µg/m³ (log scale)"); ax.set_ylabel("hours")
ax.set_title("Bishkek feed: decimal readings form a separate, implausibly low cluster")
ax.legend()
savefig(fig, "w01_bishkek_decimal_readings")

# %%
bad_dec = pm["city"].eq("Bishkek") & pm["is_decimal"]
log("4 corrupted decimal readings -> NaN", "Bishkek", bad_dec.sum(),
    "decimal values (median ~1 ug/m3) interleaved with normal ones; no other monitor reports decimals")
pm.loc[bad_dec, "value"] = np.nan

# %% [markdown]
# ## 5. Time zones
# The `datetime` column is local time **with an offset**, and the offset changes:
# Kazakhstan moved Almaty from UTC+6 to UTC+5 on **1 March 2024**, but the feed only switched its
# label on 9 March 2024. Bishkek is UTC+6, Tashkent and Dushanbe UTC+5.
#
# **Fix:** convert every record to UTC with its own offset (the absolute instant), join everything
# in UTC, and only at the end convert to each city's *legal* local time with the IANA database
# (`Asia/Almaty` already contains the 2024 change). Daily statistics use the local calendar day.

# %%
pm["offset"] = pm["datetime"].str[-6:]
display(pm.groupby(["city", "offset"])["datetime"].agg(["min", "max", "count"]))
pm["ts_utc"] = pd.to_datetime(pm["datetime"], utc=True, format="ISO8601")
dups = pm.duplicated(["location_id", "ts_utc"]).sum()
print("duplicate (station, hour) rows:", dups)
mislabeled = pm["city"].eq("Almaty") & pm["ts_utc"].between("2024-02-29 19:00", "2024-03-09 19:00")
log("5 mixed UTC offsets -> UTC", "Almaty", mislabeled.sum(),
    "offset label still +06:00 for 8 days after the 1 Mar 2024 switch; timestamps unified in UTC")

# %% [markdown]
# ## 6. Duplicate feeds (Bishkek 8827 vs 8225)
# How similar are the two copies where both report?

# %%
bk = (pm[pm["city"].eq("Bishkek")]
      .pivot_table(index="ts_utc", columns="location_id", values="value", aggfunc="first"))
both = bk.dropna()
print(f"hours in both feeds: {len(both):,}  | identical values: {(both[8827] == both[8225]).mean():.1%}"
      f"  | correlation: {both[8827].corr(both[8225]):.3f}")
print(f"hours only in 8827: {(bk[8827].notna() & bk[8225].isna()).sum():,}"
      f"  | only in 8225: {(bk[8225].notna() & bk[8827].isna()).sum():,}")

# %% [markdown]
# They are copies of the same monitor: same coordinates, ~3 in 4 hours exactly identical and
# r ≈ 0.93 (the rest look like later revisions of the same hour).
# **Decision:** keep 8827 (more complete, it is the newer feed) and fill its gaps with 8225.
# Even after merging, Bishkek has the weakest coverage (≈ 63 % of hours valid), so Bishkek
# results are reported with a caution flag.

# %%
bishkek = bk[8827].combine_first(bk[8225])
log("6 merge duplicate feeds", "Bishkek", (bk[8827].isna() & bk[8225].notna()).sum(),
    "8827 kept; gaps filled from duplicate feed 8225")

series = {"Bishkek": bishkek}
for city in ["Almaty", "Tashkent", "Dushanbe"]:
    series[city] = pm[pm["city"].eq(city)].set_index("ts_utc")["value"].sort_index()

# %% [markdown]
# ## 7. Regular hourly grid + spike (anomaly) detection
# Missing hours are simply *absent rows* in the raw files. We put every station on a complete hourly
# grid so gaps become explicit `NaN`.
#
# Then we look for **isolated spikes** — single hours that jump far above both neighbours and are
# extreme compared with the local rolling median (a Hampel filter). A real smog episode builds up
# over several hours; a one-hour jump from 19 → 967 → 7 µg/m³ is an instrument glitch.
#
# Rule: value > 100 µg/m³ **and** > 3 × the larger neighbour **and** > 6 robust SDs above the
# centred 7-hour median.

# %%
def spike_mask(s):
    med = s.rolling(7, center=True, min_periods=3).median()
    mad = (s - med).abs().rolling(7, center=True, min_periods=3).median()
    neighbour = pd.concat([s.shift(1), s.shift(-1)], axis=1).max(axis=1)
    return (s > 100) & (s > 3 * neighbour.clip(lower=5)) & ((s - med) > 6 * 1.4826 * mad.clip(lower=2))

grid_rows = []
for city, s in series.items():
    s = s[~s.index.duplicated()].asfreq("h")
    spikes = spike_mask(s)
    log("7 isolated spikes -> NaN", city, spikes.sum(), "Hampel-type rule on hourly series")
    flag = pd.Series("ok", index=s.index)
    flag[s.isna()] = "missing"
    flag[spikes] = "spike_removed"
    s = s.mask(spikes)
    grid_rows.append(pd.DataFrame({"city": city, "ts_utc": s.index, "pm25": s.values, "pm25_flag": flag.values}))
hourly = pd.concat(grid_rows, ignore_index=True)
hourly.groupby(["city", "pm25_flag"]).size().unstack(fill_value=0)

# %%
example = series["Tashkent"]["2024-07-18 00:00":"2024-07-18 12:00"]
fig, ax = plt.subplots(figsize=(8, 2.8))
ax.plot(example.index, example.values, color=CITY_COLORS["Tashkent"], marker="o", ms=4)
peak = example.idxmax()
ax.annotate(f"{example.max():.0f} µg/m³ for one hour\n→ flagged as a glitch", (peak, example.max()),
            xytext=(30, -25), textcoords="offset points", color=INK2, fontsize=9,
            arrowprops=dict(arrowstyle="-", color=GREY))
ax.set_title("Example of an isolated spike (Tashkent, 18 July 2024, UTC)")
ax.set_ylabel("PM2.5, µg/m³")
savefig(fig, "w02_spike_example")

# %% [markdown]
# ### How complete is each monitor?

# %%
hourly["month"] = hourly["ts_utc"].dt.strftime("%Y-%m")
completeness = (hourly.assign(valid=hourly["pm25"].notna())
                      .pivot_table(index="city", columns="month", values="valid", aggfunc="mean")
                      .reindex(CITIES))
fig, ax = plt.subplots(figsize=(11, 2.6))
im = ax.imshow(completeness.values * 100, aspect="auto", cmap=plt.matplotlib.colors.ListedColormap(SEQ_BLUE),
               vmin=0, vmax=100)
ax.set_yticks(range(len(CITIES)), CITIES)
ax.set_xticks(range(0, completeness.shape[1], 2), completeness.columns[::2], rotation=45, ha="right")
ax.grid(False)
cb = fig.colorbar(im, ax=ax, pad=0.01); cb.set_label("% valid hours")
ax.set_title("Share of valid hourly readings per month (white gaps = monitor offline)")
savefig(fig, "w03_completeness")
completeness.mean(axis=1).mul(100).round(1).rename("% valid hours").to_frame()

# %% [markdown]
# The State Department's feeds for Bishkek, Tashkent (and the second Bishkek copy) **stop on
# 4 March 2025**, when the U.S. embassy air-quality programme data stopped flowing. Almaty and
# Dushanbe continue to November 2025. City comparisons therefore use the **common window
# 1 Sep 2023 – 3 Mar 2025**; Almaty-only analysis uses the full period.

# %% [markdown]
# ## 8. Weather (Open-Meteo / ERA5) and CAMS model data
# JSON → tidy table. Problems found:
# * wind is in **km/h** → converted to m/s;
# * **boundary-layer height is missing for 1 Jan – 30 Jun 2024** at all four points (a gap in the
#   source archive — we checked the ERA5, ERA5-seamless and IFS model options; all are empty). We keep it
#   as `NaN` with a flag instead of inventing values;
# * reanalysis is a ~9–25 km grid-cell average, not a point measurement — fine for weather regimes,
#   but mountain/valley effects in Almaty are smoothed.

# %%
def read_open_meteo(path, city):
    js = json.loads(Path(path).read_text(encoding="utf-8"))
    d = pd.DataFrame(js["hourly"])
    d["ts_utc"] = pd.to_datetime(d.pop("time")).dt.tz_localize("UTC")
    d["city"] = city
    return d, js["hourly_units"]

weather, cams = [], []
for city in CITIES:
    w, units = read_open_meteo(RAW / "weather" / f"{city.lower()}_weather.json", city)
    c, cunits = read_open_meteo(RAW / "cams" / f"{city.lower()}_cams.json", city)
    weather.append(w); cams.append(c)
weather = pd.concat(weather, ignore_index=True)
cams = pd.concat(cams, ignore_index=True).rename(columns={"pm2_5": "cams_pm25", "pm10": "cams_pm10"})
print("weather units:", units)

weather["wind_speed_ms"] = (weather.pop("wind_speed_10m") / 3.6).round(2)
log("8 unit conversion", "all", len(weather), "wind speed km/h -> m/s")
blh_missing = weather["boundary_layer_height"].isna()
print("BLH missing between", weather.loc[blh_missing, "ts_utc"].min(), "and", weather.loc[blh_missing, "ts_utc"].max())
for c, n in weather[blh_missing].groupby("city").size().items():
    log("9 BLH gap kept as NaN", c, n, "source archive has no boundary-layer height for 2024-01-01..2024-06-30")
weather.isna().sum().to_frame("missing").T

# %% [markdown]
# ## 9. Join the three sources and add local time

# %%
df = (hourly.drop(columns="month")
            .merge(weather, on=["city", "ts_utc"], how="left", validate="one_to_one")
            .merge(cams, on=["city", "ts_utc"], how="left", validate="one_to_one"))
local = pd.Series(index=df.index, dtype="object")
for city, tz in TZ.items():
    m = df["city"].eq(city)
    local[m] = df.loc[m, "ts_utc"].dt.tz_convert(tz).dt.tz_localize(None)
df["ts_local"] = pd.to_datetime(local)
df["date_local"] = df["ts_local"].dt.normalize()
df["hour_local"] = df["ts_local"].dt.hour
df["month"] = df["ts_local"].dt.month
df["weekday"] = df["ts_local"].dt.dayofweek
df["heating_season"] = heating_season(df["date_local"])
# trim to the study window in local time
df = df[(df["date_local"] >= "2023-09-01") & (df["date_local"] <= "2025-11-14")].reset_index(drop=True)
print(df.shape)
df.head()

# %% [markdown]
# ### Sanity check of the time stamps: the New-Year fireworks test
# A wrong time zone would shift every daily cycle and silently break any hour-of-day analysis.
# Fireworks at **00:00 local time on 1 January** produce a sharp smoke spike that we can use as a
# natural clock. If our local times are right, the spike must appear around midnight.

# %%
rows = []
for city in CITIES:
    d = df[df["city"].eq(city)].set_index("ts_local")["pm25"]
    for ny in ["2024-01-01", "2025-01-01"]:
        t = pd.Timestamp(ny)
        w = d.loc[t - pd.Timedelta("3h"): t + pd.Timedelta("4h")]
        rows.append(pd.Series(w.values, index=[f"{h:02d}:00" for h in w.index.hour], name=f"{city} {ny[:4]}/{ny[2:4]}"))
fw = pd.DataFrame(rows)
fw.style.background_gradient(axis=1, cmap="Blues").format("{:.0f}", na_rep="–")

# %% [markdown]
# In Almaty, Tashkent and Dushanbe the concentration jumps within an hour or two of midnight
# (e.g. Almaty 98 → **188** µg/m³ at 00:00 on 1 Jan 2024, Dushanbe 65 → **191** at 22:00–23:00),
# so the time stamps are consistent with local time (the remaining ±1 h depends on whether the
# provider stamps the start or the end of the averaging hour). Bishkek has too many gaps to tell.
# **Conclusion:** no hidden time shift — the unusual Almaty daily cycle found in notebook 02 is real.

# %% [markdown]
# ## 10. Daily table (local calendar day)
# A daily mean is only computed when **at least 18 of 24 hours (75 %)** are valid — the usual
# completeness rule for 24-hour air-quality averages. Otherwise the day is `NaN`.

# %%
agg = df.groupby(["city", "date_local"]).agg(
    pm25_valid_hours=("pm25", "count"),
    pm25_mean=("pm25", "mean"),
    pm25_max=("pm25", "max"),
    pm25_evening=("pm25", lambda s: s[df.loc[s.index, "hour_local"].between(18, 23)].mean()),
    temp_mean=("temperature_2m", "mean"),
    temp_min=("temperature_2m", "min"),
    temp_max=("temperature_2m", "max"),
    rh_mean=("relative_humidity_2m", "mean"),
    wind_mean=("wind_speed_ms", "mean"),
    blh_mean=("boundary_layer_height", "mean"),
    blh_max=("boundary_layer_height", "max"),
    precip_sum=("precipitation", "sum"),
    snow_sum=("snowfall", "sum"),
    pressure_mean=("surface_pressure", "mean"),
    cloud_mean=("cloud_cover", "mean"),
    cams_pm25=("cams_pm25", "mean"),
).reset_index()
incomplete = agg["pm25_valid_hours"] < 18
for c, n in agg[incomplete].groupby("city").size().items():
    log("10 daily mean needs >=18 valid hours", c, n, "days set to NaN (incomplete)")
agg.loc[incomplete, ["pm25_mean", "pm25_max", "pm25_evening"]] = np.nan
agg["blh_mean"] = agg["blh_mean"].where(agg["blh_mean"].notna())  # explicit: BLH gap stays NaN

daily = agg.copy()
daily["heating_season"] = heating_season(daily["date_local"])
daily["season"] = np.where(daily["heating_season"], "Heating (15 Oct–15 Apr)", "Non-heating")
daily["month"] = daily["date_local"].dt.month
daily["weekday"] = daily["date_local"].dt.dayofweek
daily["weekend"] = daily["weekday"] >= 5
daily["aqi_category"] = pd.cut(daily["pm25_mean"], AQI_BINS, labels=AQI_LABELS)
daily["above_who"] = daily["pm25_mean"] > WHO_24H
daily["alert_day"] = daily["pm25_mean"] >= ALERT_LEVEL
daily["in_common_window"] = daily["date_local"].between(COMMON_START, COMMON_END)
num = daily.select_dtypes("float").columns
daily[num] = daily[num].round(2)
daily.groupby("city")[["pm25_mean"]].describe().round(1)

# %% [markdown]
# ## 11. Before vs after, and save

# %%
summary = pd.DataFrame({
    "raw rows (PM2.5)": pm.groupby("city").size(),
    "valid hourly values": df.groupby("city")["pm25"].count(),
    "hours on grid": df.groupby("city").size(),
    "valid days (>=18 h)": daily.groupby("city")["pm25_mean"].count(),
}).reindex(CITIES)
summary["% hours valid"] = (summary["valid hourly values"] / summary["hours on grid"] * 100).round(1)
summary

# %%
log_df = pd.DataFrame(LOG)
log_df.to_csv(PROC / "wrangling_log.csv", index=False)
out_cols = ["city", "ts_utc", "ts_local", "date_local", "hour_local", "month", "weekday", "heating_season",
            "pm25", "pm25_flag", "temperature_2m", "relative_humidity_2m", "dew_point_2m", "precipitation",
            "snowfall", "surface_pressure", "cloud_cover", "wind_speed_ms", "wind_direction_10m",
            "boundary_layer_height", "cams_pm25", "cams_pm10"]
df[out_cols].to_csv(PROC / "hourly_clean.csv", index=False)
daily.to_csv(PROC / "daily_clean.csv", index=False)
print("saved:", [p.name for p in PROC.glob("*.csv")])
log_df

# %% [markdown]
# ### Wrangling summary (what was wrong → what we did)
# | Problem in raw data | Fix |
# |---|---|
# | ozone (ppm) mixed with PM2.5 (µg/m³) in Tashkent files | kept PM2.5 rows only |
# | everything stored as text; `-999` "no data" code | typed columns; `-999` → missing |
# | small negative values (BAM noise) | set to 0 |
# | Bishkek: one third of readings are corrupt decimals (~1 µg/m³) | set to missing |
# | mixed UTC offsets, late DST-style switch in Almaty | unified in UTC, local time from IANA tz |
# | the same Bishkek monitor published twice | merged, gaps filled from the copy |
# | missing hours are absent rows | complete hourly grid, explicit NaN |
# | one-hour glitches (e.g. 967 µg/m³) | Hampel-type spike filter |
# | wind in km/h; boundary-layer height gap (H1 2024) | converted to m/s; gap kept as NaN |
# | incomplete days | daily mean only with ≥ 18 valid hours |
