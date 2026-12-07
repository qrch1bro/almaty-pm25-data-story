"""Shared constants and chart style for all notebooks."""
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
FIG = ROOT / "outputs" / "figures"
for p in (PROC, FIG):
    p.mkdir(parents=True, exist_ok=True)

CITIES = ["Almaty", "Bishkek", "Tashkent", "Dushanbe"]
TZ = {"Almaty": "Asia/Almaty", "Bishkek": "Asia/Bishkek",
      "Tashkent": "Asia/Tashkent", "Dushanbe": "Asia/Dushanbe"}

# Fixed categorical order (colour follows the city, never its rank)
CITY_COLORS = {"Almaty": "#2a78d6", "Bishkek": "#eb6834",
               "Tashkent": "#1baf7a", "Dushanbe": "#eda100"}
GREY = "#898781"
INK, INK2 = "#0b0b0b", "#52514e"
SURFACE, GRID, AXIS = "#fcfcfb", "#e1e0d9", "#c3c2b7"
SEQ_BLUE = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]

# Health thresholds for 24-h mean PM2.5 (ug/m3)
WHO_24H = 15.0            # WHO 2021 air quality guideline
# US EPA AQI breakpoints for 24-h PM2.5 (2024 revision)
AQI_BINS = [-0.1, 9.0, 35.4, 55.4, 10_000]
AQI_LABELS = ["Good", "Moderate", "Unhealthy for sensitive", "Unhealthy or worse"]
AQI_COLORS = ["#0ca30c", "#fab219", "#ec835a", "#d03b3b"]   # status palette
ALERT_LEVEL = 35.5        # alert = "Unhealthy for sensitive groups" or worse

# Common window in which all four monitors report (State Dept feeds stopped 4 Mar 2025)
COMMON_START, COMMON_END = "2023-09-01", "2025-03-03"


def heating_season(dates):
    """Almaty municipal heating season is roughly 15 Oct - 15 Apr."""
    import pandas as pd
    d = pd.DatetimeIndex(pd.to_datetime(dates))
    md = d.month * 100 + d.day
    return pd.Series((md >= 1015) | (md <= 415), index=getattr(dates, "index", None)).values


def apply_style():
    mpl.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "figure.dpi": 110, "savefig.dpi": 160, "savefig.bbox": "tight",
        "font.family": ["Segoe UI", "DejaVu Sans", "sans-serif"], "font.size": 10,
        "axes.edgecolor": AXIS, "axes.linewidth": 0.8, "axes.labelcolor": INK2,
        "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlecolor": INK,
        "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "xtick.color": GREY, "ytick.color": GREY, "xtick.labelcolor": INK2, "ytick.labelcolor": INK2,
        "lines.linewidth": 2.0, "legend.frameon": False, "legend.fontsize": 9,
        "axes.prop_cycle": mpl.cycler(color=list(CITY_COLORS.values())),
    })


def savefig(fig, name):
    fig.savefig(FIG / f"{name}.png")
    plt.show()
