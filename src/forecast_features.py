"""Feature construction for the next-day PM2.5 model.

Identical to notebook 03, section 1 — shared by the training script and the app so both
build the inputs the same way. One row = one forecast for day D, issued at the end of day D-1.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

WEATHER = ["temp_mean", "temp_min", "wind_mean", "blh_mean", "rh_mean",
           "precip_sum", "snow_sum", "pressure_mean", "cloud_mean"]
FEATURES = (["pm_lag1", "pm_lag2", "pm_mean3", "pm_mean7", "pm_max_lag1", "pm_evening_lag1"]
            + WEATHER + ["temp_change", "pressure_change", "cams_pm25",
                         "doy_sin", "doy_cos", "weekday", "heating"])


def is_heating(dates) -> np.ndarray:
    """Almaty municipal heating season, roughly 15 Oct – 15 Apr."""
    d = pd.DatetimeIndex(pd.to_datetime(dates))
    md = d.month * 100 + d.day
    return np.asarray((md >= 1015) | (md <= 415))


def calendar_features(dates) -> pd.DataFrame:
    d = pd.DatetimeIndex(pd.to_datetime(dates))
    doy = d.dayofyear
    return pd.DataFrame({"doy_sin": np.sin(2 * np.pi * doy / 365.25),
                         "doy_cos": np.cos(2 * np.pi * doy / 365.25),
                         "weekday": d.dayofweek,
                         "heating": is_heating(d).astype(int)}, index=d)


def build_features(a: pd.DataFrame) -> pd.DataFrame:
    """a: daily Almaty table indexed by a complete daily DatetimeIndex (asfreq('D'))."""
    pm = a["pm25_mean"]
    X = pd.DataFrame(index=a.index)
    X["pm_lag1"] = pm.shift(1)
    X["pm_lag2"] = pm.shift(2)
    X["pm_mean3"] = pm.shift(1).rolling(3, min_periods=2).mean()
    X["pm_mean7"] = pm.shift(1).rolling(7, min_periods=4).mean()
    X["pm_max_lag1"] = a["pm25_max"].shift(1)
    X["pm_evening_lag1"] = a["pm25_evening"].shift(1)
    for col in WEATHER:
        X[col] = a[col]
    X["temp_change"] = a["temp_mean"] - a["temp_mean"].shift(1)
    X["pressure_change"] = a["pressure_mean"] - a["pressure_mean"].shift(1)
    X["cams_pm25"] = a["cams_pm25"]
    X = X.join(calendar_features(a.index))
    return X[FEATURES]


def make_model() -> HistGradientBoostingRegressor:
    return HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_leaf_nodes=15,
                                         min_samples_leaf=10, l2_regularization=1.0, random_state=0)
