"""Almaty Air Alert — a small mobile-style app on top of the CSS 330 project.

Run:  python -m streamlit run app/app.py
Pages (bottom bar): Tomorrow · 3-day outlook · Map · History · Settings
* Tomorrow  — tomorrow's daily PM2.5 from the gradient-boosting model, live weather + CAMS from Open-Meteo.
* 3 days    — tomorrow plus a recursive 2–3-day outlook (less certain, wider ranges).
* Map       — the four Central Asian capitals from the project's cleaned data.
* History   — the honest walk-forward forecasts (never trained on the future) for any past day.
* Settings  — language, alert threshold, recent PM2.5 and weather inputs.
"""
import sys
from datetime import date, timedelta
from pathlib import Path

import altair as alt
import joblib
import numpy as np
import pandas as pd
import requests
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]

# Pressing ▶ "Run Python File" in VS Code (or `python app/app.py`) starts plain Python, not Streamlit:
# relaunch through Streamlit from the project folder so .streamlit/config.toml (theme) is picked up.
if __name__ == "__main__" and not st.runtime.exists():
    import subprocess
    sys.exit(subprocess.call([sys.executable, "-m", "streamlit", "run", str(Path(__file__).resolve()), *sys.argv[1:]],
                             cwd=ROOT))

sys.path.insert(0, str(ROOT / "src"))
from forecast_features import calendar_features, is_heating  # noqa: E402

st.set_page_config(page_title="Almaty Air Alert", page_icon="☁️", layout="centered",
                   initial_sidebar_state="collapsed")

# ------------------------------------------------------------------ look & feel
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Nunito:wght@400;600;700;800;900&display=swap');
html, body, .stApp, p, label, input, textarea, h1, h2, h3, [data-testid="stMarkdownContainer"] {font-family:'Nunito','Segoe UI',sans-serif;}
.stApp {background:#f6efe6;}
header[data-testid="stHeader"] {background:transparent; height:0;}
[data-testid="stToolbar"], [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stDecoration"] {display:none;}
.block-container {max-width:440px; padding:1.1rem 1rem 7.5rem;}
.topbar {display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;}
.circle {width:42px; height:42px; border-radius:50%; background:#fff; display:flex; align-items:center; justify-content:center; box-shadow:0 4px 12px rgba(120,90,60,.10); font-size:19px; position:relative;}
.dot {position:absolute; top:8px; right:9px; width:9px; height:9px; border-radius:50%; background:#e8615b; border:2px solid #fff;}
.loc {background:#fff; border-radius:999px; padding:8px 18px; font-weight:800; color:#3b302a; box-shadow:0 4px 12px rgba(120,90,60,.10);}
.hero {text-align:center;}
.bignum {font-size:96px; font-weight:900; line-height:.95; color:#2f2925; letter-spacing:-3px;}
.unit {font-size:20px; font-weight:800; color:#8a7d72; letter-spacing:0;}
.pill {display:inline-block; border-radius:999px; padding:7px 18px; font-weight:800; font-size:16px; margin-top:10px;}
.sub {color:#8a7d72; font-size:14px; font-weight:600; margin-top:8px;}
.tiles {display:grid; grid-template-columns:repeat(3,1fr); gap:10px; margin:18px 0 12px;}
.tile {background:#fff; border-radius:24px; padding:14px 6px 12px; text-align:center; box-shadow:0 6px 16px rgba(120,90,60,.08);}
.ticon {width:42px; height:42px; border-radius:50%; margin:0 auto 6px; display:flex; align-items:center; justify-content:center; font-size:20px;}
.tval {font-size:20px; font-weight:900; color:#2f2925;}
.tlab {font-size:11px; font-weight:800; color:#9b8f84; text-transform:uppercase; letter-spacing:.4px;}
.card {background:#fff; border-radius:24px; padding:14px 16px; box-shadow:0 6px 16px rgba(120,90,60,.08); margin-bottom:10px;}
.advice {border-radius:22px; padding:14px 16px; font-weight:700; font-size:15px; line-height:1.45;}
.title {font-size:26px; font-weight:900; color:#2f2925; margin:6px 0 2px;}
.note {color:#8a7d72; font-size:13px; font-weight:600; margin-bottom:12px;}
.row {display:flex; align-items:center; gap:10px;}
.dname {font-size:17px; font-weight:900; color:#2f2925; line-height:1.1;}
.ddate {font-size:12px; font-weight:700; color:#9b8f84;}
.rval {font-size:20px; font-weight:900; color:#2f2925; min-width:44px; text-align:right;}
.track {flex:1; height:8px; background:#efe7dc; border-radius:99px; position:relative;}
.chip {display:inline-block; background:#fff; border-radius:999px; padding:6px 12px; font-size:12px; font-weight:800; color:#6b5f55; margin:0 4px 6px 0; box-shadow:0 3px 8px rgba(120,90,60,.08);}
.st-key-nav {position:fixed; bottom:14px; left:50%; transform:translateX(-50%); width:min(420px,94vw); z-index:999; background:#fff; border-radius:30px; padding:8px 8px 6px; box-shadow:0 10px 28px rgba(120,90,60,.18);}
.st-key-nav [data-testid="stButtonGroup"], .st-key-nav [data-testid="stButtonGroup"] > div {width:100% !important; max-width:none !important; flex:1 1 auto !important; display:flex !important; gap:4px !important; flex-wrap:nowrap !important;}
.st-key-nav button {flex:1 1 0 !important; min-width:0 !important; border:none !important; background:transparent !important; border-radius:20px !important; padding:6px 2px !important; min-height:56px; color:#8a7d72 !important; box-shadow:none !important;}
.st-key-nav button p {font-size:11px !important; font-weight:800 !important; margin:0 !important; white-space:nowrap;}
.st-key-nav button span[data-has-shortcut] {display:flex !important; flex-direction:column !important; align-items:center !important; gap:2px !important;}
.st-key-nav button [data-testid="stIconMaterial"] {font-size:22px !important; margin:0 !important;}
.st-key-nav button[data-testid="stBaseButton-segmented_controlActive"] {background:#fde4e1 !important; color:#e2574c !important;}
.st-key-hist_card, .st-key-set_card1, .st-key-set_card2, .st-key-set_card3 {background:#fff; border-radius:24px; padding:6px 4px; box-shadow:0 6px 16px rgba(120,90,60,.08); border:none !important;}
[data-testid="stExpander"] details {border:none; background:#fbf7f1; border-radius:18px;}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

# ------------------------------------------------------------------ constants
CAT_KEYS = ["good", "moderate", "usg", "unhealthy"]
CAT_UPPER = [9.0, 35.4, 55.4, 1e9]                          # US EPA 24-h PM2.5 breakpoints (2024)
CAT_COLOR = ["#5cc58a", "#f6bf3c", "#f39462", "#e8615b"]
CAT_TINT = ["#e3f6ea", "#fff3d1", "#ffe6d8", "#fde2e0"]
CAT_TEXT = ["#2f7a4f", "#8a6100", "#9a4a1f", "#a3322c"]
T = {
    "Қазақша": {
        "nav": ["Ертең", "3 күн", "Карта", "Тарих", "Баптау"], "city": "Алматы",
        "cats": ["Жақсы", "Орташа", "Сезімталдарға зиянды", "Зиянды"],
        "range": "80% ықтимал аралық", "chance": "Ескерту", "temp": "Температура", "wind": "Жел",
        "who": "ДДҰ нормасынан {x}× жоғары", "cams": "CAMS моделі {v} µg/m³ көрсетеді",
        "out_t": "3 күндік болжам", "out_n": "Ертеңгі болжам ең сенімді; 2–3-күн — шамамен (аралық кеңірек).",
        "map_t": "Орталық Азия астаналары", "map_n": "АҚШ елшіліктерінің бірдей датчиктері, 2023-09 – 2025-03.",
        "metrics": ["Жылыту маусымы", "Барлық күндер", "Қауіпті күндер %"], "scale": "AQI шкаласы",
        "hist_t": "Модель көрмеген күндер", "hist_n": "Әр ай тек өткен деректерге үйретілген модельмен болжанды.",
        "pick": "Күнді таңдаңыз", "obs": "Факт", "ours": "Біздің болжам", "outcome": "Нәтиже",
        "caught": "Ұсталған қауіпті күндер", "right": "Дұрыс ескертулер", "cams_c": "CAMS ұстаған",
        "set_t": "Баптау", "lang": "Тіл", "thr": "Ескерту шегі (µg/m³)",
        "recent": "Соңғы күндердегі PM2.5 (тәуліктік орташа)",
        "recent_n": "Бастапқы мәндер — CAMS бағасы, өлшем емес. IQAir/AirKaz мәндерін жазсаңыз, болжам дәлірек.",
        "today": "Бүгін", "yday": "Кеше", "d2": "2 күн бұрын", "w7": "Соңғы 7 күн орташа",
        "adv": "Қосымша: бүгінгі шың және кешкі деңгей", "peak": "Бүгінгі ең жоғары сағат", "eve": "18:00–23:00 орташа",
        "wx": "Ертеңгі ауа райы (өзгертуге болады)", "reset": "Болжамнан қайта толтыру",
        "days": ["Дүйсенбі", "Сейсенбі", "Сәрсенбі", "Бейсенбі", "Жұма", "Сенбі", "Жексенбі"],
        "months": ["қаңтар", "ақпан", "наурыз", "сәуір", "мамыр", "маусым", "шілде", "тамыз", "қыркүйек", "қазан", "қараша", "желтоқсан"],
        "tmr": "Ертең", "offline": "Желіде болжам жоқ — қыстың әдеттегі мәндері қолданылды.",
        "advice": ["Ауа таза. Далада еркін серуендеуге болады.",
                   "Ауа қолайлы. Өте сезімтал адамдар далада ұзақ ауыр жүктемеден аулақ болсын.",
                   "Сезімтал топтарға зиянды: балалар, қарттар, демікпесі барлар далада аз болсын, терезені жабық ұстаңыз.",
                   "Барлығына зиянды: далада спортпен айналыспаңыз, N95/FFP2 маска киіңіз, ауа тазартқыш қолданыңыз."]},
    "Русский": {
        "nav": ["Завтра", "3 дня", "Карта", "История", "Настройки"], "city": "Алматы",
        "cats": ["Хорошо", "Умеренно", "Вредно для чувствительных", "Вредно"],
        "range": "80% вероятный диапазон", "chance": "Тревога", "temp": "Температура", "wind": "Ветер",
        "who": "в {x}× выше нормы ВОЗ", "cams": "модель CAMS показывает {v} µg/m³",
        "out_t": "Прогноз на 3 дня", "out_n": "Завтра — самый надёжный прогноз; 2–3 дни — ориентировочно (шире диапазон).",
        "map_t": "Столицы Центральной Азии", "map_n": "Одинаковые датчики посольств США, 2023-09 – 2025-03.",
        "metrics": ["Отопительный сезон", "Все дни", "Опасные дни %"], "scale": "Шкала AQI",
        "hist_t": "Дни, которых модель не видела", "hist_n": "Каждый месяц предсказан моделью, обученной только на прошлом.",
        "pick": "Выберите день", "obs": "Факт", "ours": "Наш прогноз", "outcome": "Итог",
        "caught": "Пойманные опасные дни", "right": "Верные тревоги", "cams_c": "Поймал CAMS",
        "set_t": "Настройки", "lang": "Язык", "thr": "Порог тревоги (µg/m³)",
        "recent": "PM2.5 за последние дни (среднесуточно)",
        "recent_n": "Начальные значения — оценка CAMS, не измерение. Введите данные IQAir/AirKaz для точности.",
        "today": "Сегодня", "yday": "Вчера", "d2": "2 дня назад", "w7": "Среднее за 7 дней",
        "adv": "Дополнительно: пик и вечерний уровень сегодня", "peak": "Максимальный час сегодня", "eve": "Среднее 18:00–23:00",
        "wx": "Погода на завтра (можно изменить)", "reset": "Заполнить из прогноза",
        "days": ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"],
        "months": ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"],
        "tmr": "Завтра", "offline": "Нет онлайн-прогноза — использованы типичные зимние значения.",
        "advice": ["Воздух чистый. Можно спокойно гулять.",
                   "Воздух приемлемый. Особо чувствительным лучше сократить долгие нагрузки на улице.",
                   "Вредно для чувствительных: детям, пожилым, астматикам меньше быть на улице, окна держите закрытыми.",
                   "Вредно для всех: избегайте спорта на улице, надевайте маску N95/FFP2, включите очиститель воздуха."]},
    "English": {
        "nav": ["Tomorrow", "3 days", "Map", "History", "Settings"], "city": "Almaty",
        "cats": ["Good", "Moderate", "Unhealthy for sensitive", "Unhealthy"],
        "range": "80% likely range", "chance": "Alert", "temp": "Temperature", "wind": "Wind",
        "who": "{x}× the WHO guideline", "cams": "the CAMS model says {v} µg/m³",
        "out_t": "3-day outlook", "out_n": "Tomorrow is the most reliable; days 2–3 are approximate (wider ranges).",
        "map_t": "Central Asian capitals", "map_n": "Identical U.S. Embassy monitors, 2023-09 – 2025-03.",
        "metrics": ["Heating season", "All days", "Alert days %"], "scale": "AQI scale",
        "hist_t": "Days the model never saw", "hist_n": "Each month was predicted by a model trained only on the past.",
        "pick": "Pick a day", "obs": "Observed", "ours": "Our forecast", "outcome": "Outcome",
        "caught": "Alert days caught", "right": "Warnings right", "cams_c": "Caught by CAMS",
        "set_t": "Settings", "lang": "Language", "thr": "Alert threshold (µg/m³)",
        "recent": "Recent PM2.5 (daily mean)",
        "recent_n": "Defaults are CAMS estimates, not measurements. Enter IQAir/AirKaz values for a better forecast.",
        "today": "Today", "yday": "Yesterday", "d2": "2 days ago", "w7": "Last 7-day average",
        "adv": "Advanced: today's peak and evening level", "peak": "Highest hour today", "eve": "Mean 18:00–23:00",
        "wx": "Tomorrow's weather (editable)", "reset": "Refill from forecast",
        "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        "months": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
        "tmr": "Tomorrow", "offline": "No live forecast — typical winter values are used.",
        "advice": ["Air is clean. Enjoy the outdoors.",
                   "Acceptable air. Unusually sensitive people should limit long outdoor exertion.",
                   "Unhealthy for sensitive groups: children, the elderly and people with asthma should limit time outdoors; keep windows closed.",
                   "Unhealthy for everyone: avoid outdoor exercise, wear an N95/FFP2 mask, use an air purifier."]},
}
FALLBACK = {"temp_mean": -5.0, "temp_min": -9.0, "wind_mean": 1.2, "blh_mean": 120.0, "rh_mean": 75.0,
            "precip_sum": 0.0, "snow_sum": 0.0, "pressure_mean": 928.0, "cloud_mean": 60.0, "cams_pm25": 30.0}
CITY_POS = {"Almaty": (270, 68), "Bishkek": (216, 80), "Tashkent": (95, 122), "Dushanbe": (84, 197)}
# (bubble dx, bubble dy, name dx, name dy, text-anchor) so that Almaty and Bishkek labels don't collide
CITY_LABEL = {"Almaty": (8, -30, 16, 5, "start"), "Bishkek": (-28, -30, -6, 26, "middle"),
              "Tashkent": (0, -30, 0, 26, "middle"), "Dushanbe": (0, -30, 0, 26, "middle")}
CITY_KZ = {"Almaty": "Алматы", "Bishkek": "Бішкек", "Tashkent": "Ташкент", "Dushanbe": "Душанбе"}


def cat_index(v: float) -> int:
    return next(i for i, u in enumerate(CAT_UPPER) if v <= u)


def fmt_day(d: date, L: dict) -> str:
    return f"{L['days'][d.weekday()]}, {d.day} {L['months'][d.month - 1]}"


# ------------------------------------------------------------------ mascot (original artwork)
def mascot(i: int, size: int = 190) -> str:
    fill = ["#d6f2df", "#ffeaa8", "#ffd4b8", "#f9c0bd"][i]
    cheek = ["#ff9fae", "#ff9f9f", "#ff8f8f", "#f07f7f"][i]
    parts = ['<svg viewBox="0 0 220 175" width="%d" height="%d" xmlns="http://www.w3.org/2000/svg">' % (size, int(size * .8))]
    if i == 0:  # little sun behind a happy cloud
        rays = "".join(f'<line x1="{168 + 30 * np.cos(a):.1f}" y1="{42 + 30 * np.sin(a):.1f}" x2="{168 + 40 * np.cos(a):.1f}" '
                       f'y2="{42 + 40 * np.sin(a):.1f}" stroke="#f8b733" stroke-width="6" stroke-linecap="round"/>'
                       for a in np.linspace(0, 2 * np.pi, 9)[:-1])
        parts.append(f'{rays}<circle cx="168" cy="42" r="22" fill="#ffcf4a"/>')
    if i >= 2:  # smog specks
        for x, y, r in [(26, 46, 5), (196, 60, 4), (186, 140, 6), (34, 132, 4), (60, 24, 3), (204, 104, 3)]:
            parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#b9aca1" opacity=".7"/>')
    parts.append(f'<ellipse cx="110" cy="164" rx="70" ry="7" fill="#e7dccd"/>'
                 f'<g fill="{fill}"><circle cx="68" cy="100" r="40"/><circle cx="110" cy="74" r="52"/>'
                 f'<circle cx="153" cy="102" r="38"/><rect x="44" y="100" width="132" height="44" rx="22"/></g>')
    eyes_y = 100
    if i >= 2:  # worried brows
        parts.append('<path d="M86 88 Q93 82 101 83" stroke="#3b2f2f" stroke-width="4" fill="none" stroke-linecap="round"/>'
                     '<path d="M134 88 Q127 82 119 83" stroke="#3b2f2f" stroke-width="4" fill="none" stroke-linecap="round"/>')
    parts.append(f'<ellipse cx="96" cy="{eyes_y}" rx="6.5" ry="8.5" fill="#3b2f2f"/><ellipse cx="124" cy="{eyes_y}" rx="6.5" ry="8.5" fill="#3b2f2f"/>'
                 f'<circle cx="98" cy="{eyes_y - 3}" r="2.2" fill="#fff"/><circle cx="126" cy="{eyes_y - 3}" r="2.2" fill="#fff"/>'
                 f'<circle cx="80" cy="116" r="8" fill="{cheek}" opacity=".55"/><circle cx="140" cy="116" r="8" fill="{cheek}" opacity=".55"/>')
    if i == 0:
        parts.append('<path d="M98 116 Q110 130 122 116" stroke="#3b2f2f" stroke-width="4" fill="none" stroke-linecap="round"/>')
    elif i == 1:
        parts.append('<path d="M100 119 Q110 125 120 119" stroke="#3b2f2f" stroke-width="4" fill="none" stroke-linecap="round"/>')
    elif i == 2:
        parts.append('<path d="M100 124 Q110 117 120 124" stroke="#3b2f2f" stroke-width="4" fill="none" stroke-linecap="round"/>')
    else:  # wearing a mask
        parts.append('<path d="M90 114 L64 106 M130 114 L156 106" stroke="#e9e3dc" stroke-width="3"/>'
                     '<rect x="88" y="108" width="44" height="26" rx="9" fill="#ffffff" stroke="#e3dbd2" stroke-width="2"/>'
                     '<path d="M94 117 H126 M94 124 H126" stroke="#e3dbd2" stroke-width="2"/>')
    parts.append("</svg>")
    return "".join(parts)


# ------------------------------------------------------------------ data
@st.cache_resource(show_spinner="Preparing the model …")
def load_bundle():
    """Load the saved model; refit it from the project data if the file is missing or was saved
    with another scikit-learn version (e.g. on Streamlit Community Cloud)."""
    import sklearn
    from train_app_model import build_bundle
    try:
        b = joblib.load(ROOT / "app" / "model.joblib")
        if b.get("sklearn_version") == sklearn.__version__:
            return b
    except Exception:
        pass
    return build_bundle()


@st.cache_data
def load_walk_forward():
    return pd.read_csv(ROOT / "dashboard" / "data" / "forecast_almaty.csv", parse_dates=["date_local"]).dropna(subset=["actual", "gbm"])


@st.cache_data
def city_stats():
    d = pd.read_csv(ROOT / "data" / "processed" / "daily_clean.csv", parse_dates=["date_local"])
    d = d[d["in_common_window"] & d["pm25_mean"].notna()]
    return pd.DataFrame({
        "heating": d[d["heating_season"]].groupby("city")["pm25_mean"].mean(),
        "all": d.groupby("city")["pm25_mean"].mean(),
        "alert": d.groupby("city")["alert_day"].mean() * 100,
    }).round(0)


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_live(lat: float, lon: float) -> pd.DataFrame:
    hourly = ["temperature_2m", "relative_humidity_2m", "precipitation", "snowfall", "surface_pressure",
              "cloud_cover", "wind_speed_10m", "boundary_layer_height"]
    w = pd.DataFrame(requests.get("https://api.open-meteo.com/v1/forecast", timeout=20, params={
        "latitude": lat, "longitude": lon, "hourly": ",".join(hourly), "past_days": 1, "forecast_days": 5,
        "timezone": "Asia/Almaty"}).json()["hourly"])
    w["date"] = pd.to_datetime(w["time"]).dt.date
    wd = w.groupby("date").agg(temp_mean=("temperature_2m", "mean"), temp_min=("temperature_2m", "min"),
                               rh_mean=("relative_humidity_2m", "mean"), precip_sum=("precipitation", "sum"),
                               snow_sum=("snowfall", "sum"), pressure_mean=("surface_pressure", "mean"),
                               cloud_mean=("cloud_cover", "mean"), wind_mean=("wind_speed_10m", "mean"),
                               blh_mean=("boundary_layer_height", "mean"))
    wd["wind_mean"] = wd["wind_mean"] / 3.6
    c = pd.DataFrame(requests.get("https://air-quality-api.open-meteo.com/v1/air-quality", timeout=20, params={
        "latitude": lat, "longitude": lon, "hourly": "pm2_5", "past_days": 7, "forecast_days": 5,
        "timezone": "Asia/Almaty"}).json()["hourly"])
    c["date"] = pd.to_datetime(c["time"]).dt.date
    return wd.join(c.groupby("date")["pm2_5"].mean().rename("cams_pm25"), how="outer").round(2)


def weather_for(live: pd.DataFrame, d: date) -> dict:
    row = live.loc[d].to_dict() if (live is not None and d in live.index) else {}
    return {k: (float(row[k]) if pd.notna(row.get(k, np.nan)) else v) for k, v in FALLBACK.items()}


bundle = load_bundle()
wf = load_walk_forward()
today = date.today()
tomorrow = today + timedelta(days=1)
try:
    live = fetch_live(bundle["station"]["lat"], bundle["station"]["lon"])
    online = True
except Exception:
    live, online = None, False


def cams_on(d: date, default: float) -> float:
    if live is None or d not in live.index or pd.isna(live.loc[d, "cams_pm25"]):
        return default
    return float(round(live.loc[d, "cams_pm25"], 1))


# ------------------------------------------------------------------ persistent settings (survive page switches)
def defaults_from_forecast() -> dict:
    heat = "heating" if is_heating([tomorrow])[0] else "non_heating"
    r = bundle["ratios"]
    p0, p1, p2 = cams_on(today, 30.0), cams_on(today - timedelta(days=1), 30.0), cams_on(today - timedelta(days=2), 30.0)
    last7 = [cams_on(today - timedelta(days=k), np.nan) for k in range(7)]
    tw = weather_for(live, tomorrow)
    out = {"pm0": p0, "pm1": p1, "pm2": p2, "pm7": float(round(np.nanmean([p0, p1, p2] + last7[3:]), 1)),
           "pmax": round(p0 * r["max_to_mean"][heat], 1), "peve": round(p0 * r["evening_to_mean"][heat], 1)}
    out.update({f"w_{k}": round(v, 2) for k, v in tw.items()})
    return out


if "init" not in st.session_state:
    st.session_state.update(defaults_from_forecast())
    st.session_state.update({"init": True, "lang": "Қазақша", "thr": 35.5, "nav": "tomorrow", "last_nav": "tomorrow"})


def keep(label, mkey, widget, **kw):
    """Widget whose value is mirrored in session_state[mkey], so it survives page switches."""
    wkey = "ui_" + mkey
    if wkey not in st.session_state:
        st.session_state[wkey] = st.session_state[mkey]
    widget(label, key=wkey, on_change=lambda: st.session_state.__setitem__(mkey, st.session_state[wkey]), **kw)


L = T[st.session_state.lang]
S = st.session_state


# ------------------------------------------------------------------ forecasting
def predict_days(n: int = 3) -> list:
    r = bundle["ratios"]
    hist = [S.pm2, S.pm1, S.pm0]
    preds = []
    prev = weather_for(live, today)
    out = []
    for k in range(1, n + 1):
        d = today + timedelta(days=k)
        if k == 1:
            w = {key: S[f"w_{key}"] for key in FALLBACK}
            pmax, peve, mean7 = S.pmax, S.peve, S.pm7
        else:
            if live is None or d not in live.index:
                break
            w = weather_for(live, d)
            heat = "heating" if is_heating([d])[0] else "non_heating"
            pmax, peve = hist[-1] * r["max_to_mean"][heat], hist[-1] * r["evening_to_mean"][heat]
            mean7 = (S.pm7 * (8 - k) + sum(preds)) / 7      # oldest days replaced by our own predictions
        row = {"pm_lag1": hist[-1], "pm_lag2": hist[-2], "pm_mean3": float(np.mean(hist[-3:])), "pm_mean7": mean7,
               "pm_max_lag1": pmax, "pm_evening_lag1": peve, **{k2: w[k2] for k2 in FALLBACK},
               "temp_change": w["temp_mean"] - prev["temp_mean"], "pressure_change": w["pressure_mean"] - prev["pressure_mean"],
               **calendar_features([d]).iloc[0].to_dict()}
        pred = float(np.expm1(bundle["model"].predict(pd.DataFrame([row])[bundle["features"]]))[0])
        res = np.array(bundle["residuals"]["heating" if is_heating([d])[0] else "non_heating"]) * np.sqrt(k)
        lo, hi = pred * np.exp(np.quantile(res, [0.1, 0.9]))
        out.append({"date": d, "pred": pred, "lo": lo, "hi": hi, "p_alert": float(np.mean(pred * np.exp(res) >= S.thr)),
                    "temp": w["temp_mean"], "wind": w["wind_mean"], "cams": w["cams_pm25"]})
        preds.append(pred)
        hist.append(pred)
        prev = w
    return out


def topbar(alert: bool):
    dot = '<span class="dot"></span>' if alert else ""
    st.markdown(f'<div class="topbar"><div class="circle">☁️</div><div class="loc">📍 {L["city"]}</div>'
                f'<div class="circle">🔔{dot}</div></div>', unsafe_allow_html=True)


days = predict_days(3)
page = S.nav or S.last_nav

# ================================================================== pages
if page == "tomorrow":
    f = days[0]
    i = cat_index(f["pred"])
    topbar(f["pred"] >= S.thr)
    if not online:
        st.caption(L["offline"])
    st.markdown(
        f'<div class="hero">{mascot(i)}'
        f'<div class="sub" style="margin:0 0 4px">{L["tmr"]} · {fmt_day(f["date"], L)}</div>'
        f'<div class="bignum">{f["pred"]:.0f}<span class="unit"> µg/m³</span></div>'
        f'<div class="pill" style="background:{CAT_TINT[i]};color:{CAT_TEXT[i]}">● {L["cats"][i]}</div>'
        f'<div class="sub">{L["range"]}: {f["lo"]:.0f}–{f["hi"]:.0f} · {L["who"].format(x=f"{f["pred"] / 15:.1f}")}</div></div>'
        f'<div class="tiles">'
        f'<div class="tile"><div class="ticon" style="background:#fde4e1">🔔</div><div class="tval">{f["p_alert"]:.0%}</div><div class="tlab">{L["chance"]}</div></div>'
        f'<div class="tile"><div class="ticon" style="background:#e3f2fd">🌡️</div><div class="tval">{f["temp"]:.0f}°</div><div class="tlab">{L["temp"]}</div></div>'
        f'<div class="tile"><div class="ticon" style="background:#ede7f6">💨</div><div class="tval">{f["wind"]:.1f}<span style="font-size:12px"> m/s</span></div><div class="tlab">{L["wind"]}</div></div></div>'
        f'<div class="advice" style="background:{CAT_TINT[i]};color:{CAT_TEXT[i]}">{L["advice"][i]}</div>'
        f'<div class="sub" style="text-align:center">{L["cams"].format(v=f"{f["cams"]:.0f}")}</div>',
        unsafe_allow_html=True)

elif page == "outlook":
    topbar(any(d["pred"] >= S.thr for d in days))
    st.markdown(f'<div class="title">{L["out_t"]}</div><div class="note">{L["out_n"]}</div>', unsafe_allow_html=True)
    rows = []
    for d in days:
        i = cat_index(d["pred"])
        lo_pct, hi_pct, p_pct = (min(d["lo"], 150) / 150 * 100, min(d["hi"], 150) / 150 * 100, min(d["pred"], 150) / 150 * 100)
        rows.append(
            f'<div class="card"><div class="row"><div style="flex:0 0 112px"><div class="dname">{L["days"][d["date"].weekday()]}</div>'
            f'<div class="ddate">{d["date"].day} {L["months"][d["date"].month - 1]}</div></div>'
            f'<div style="flex:0 0 46px">{mascot(i, 46)}</div><div class="rval">{d["pred"]:.0f}</div>'
            f'<div class="track"><div style="position:absolute;left:{lo_pct:.0f}%;width:{max(hi_pct - lo_pct, 2):.0f}%;height:8px;border-radius:99px;background:{CAT_COLOR[i]};opacity:.55"></div>'
            f'<div style="position:absolute;left:calc({p_pct:.0f}% - 6px);top:-3px;width:14px;height:14px;border-radius:50%;background:{CAT_COLOR[i]};border:2px solid #fff"></div></div></div>'
            f'<div class="ddate" style="margin-top:6px">{L["cats"][i]} · {L["chance"]} {d["p_alert"]:.0%} · {d["temp"]:.0f}° · {d["wind"]:.1f} m/s</div></div>')
    st.markdown("".join(rows), unsafe_allow_html=True)
    scale = "".join(f'<div style="flex:1;height:10px;background:{c}"></div>' for c in CAT_COLOR)
    st.markdown(f'<div class="card"><div class="tlab" style="text-align:left;margin-bottom:8px">{L["scale"]}</div>'
                f'<div style="display:flex;border-radius:99px;overflow:hidden">{scale}</div>'
                f'<div style="display:flex;justify-content:space-between;font-size:11px;font-weight:700;color:#9b8f84;margin-top:6px">'
                f'<span>0</span><span>9</span><span>35.5</span><span>55.5</span><span>150+</span></div></div>', unsafe_allow_html=True)

elif page == "map":
    topbar(days[0]["pred"] >= S.thr)
    st.markdown(f'<div class="title">{L["map_t"]}</div><div class="note">{L["map_n"]}</div>', unsafe_allow_html=True)
    METRICS = ["heating", "all", "alert"]
    col = st.segmented_control("metric", METRICS, default="heating", label_visibility="collapsed", key="map_metric",
                               format_func=lambda m: L["metrics"][METRICS.index(m)]) or "heating"
    cs = city_stats()
    pins = []
    for c, (x, y) in CITY_POS.items():
        v = cs.loc[c, col]
        i = cat_index(cs.loc[c, "heating" if col == "alert" else col])
        name = CITY_KZ[c] if S.lang != "English" else c
        label = f"{v:.0f}%" if col == "alert" else f"{v:.0f}"
        warn = "*" if c == "Bishkek" else ""
        bdx, bdy, ndx, ndy, anchor = CITY_LABEL[c]
        pins.append(f'<circle cx="{x}" cy="{y}" r="11" fill="#fff"/><circle cx="{x}" cy="{y}" r="7" fill="{CAT_COLOR[i]}"/>'
                    f'<rect x="{x + bdx - 30}" y="{y + bdy - 14}" width="60" height="28" rx="14" fill="{CAT_TINT[i]}" stroke="#fff" stroke-width="2"/>'
                    f'<text x="{x + bdx}" y="{y + bdy + 5}" text-anchor="middle" font-size="14" font-weight="900" fill="{CAT_TEXT[i]}">{label}</text>'
                    f'<text x="{x + ndx}" y="{y + ndy}" text-anchor="{anchor}" font-size="12" font-weight="800" fill="#4a3f37">{name}{warn}</text>')
    mountains = "".join(f'<path d="M{x} {y} l14 -22 l14 22 z" fill="#b8d8a8"/><path d="M{x + 9} {y - 14} l5 -8 l5 8 z" fill="#fff"/>'
                        for x, y in [(190, 140), (220, 134), (250, 142), (310, 138), (130, 236), (156, 228), (112, 226)])
    st.markdown(
        f'<div class="card" style="padding:8px"><svg viewBox="0 0 360 260" width="100%" xmlns="http://www.w3.org/2000/svg">'
        f'<rect width="360" height="260" rx="20" fill="#bfe9e4"/>'
        f'<path d="M24 46 Q110 12 232 28 Q334 18 344 88 Q352 176 300 232 Q204 254 108 246 Q26 238 20 160 Q12 92 24 46 Z" fill="#f7e3a1"/>'
        f'<path d="M150 70 Q200 40 280 50 Q330 70 320 130 Q260 150 200 140 Q150 120 150 70 Z" fill="#f4d58a" opacity=".6"/>'
        f'{mountains}<ellipse cx="282" cy="96" rx="20" ry="6" fill="#8fd3cb"/>{"".join(pins)}</svg></div>',
        unsafe_allow_html=True)
    st.caption("* Bishkek: only 230 valid days (corrupted feed) — not ranked." if S.lang == "English"
               else "* Бішкек: тек 230 жарамды күн (дерек бүлінген) — рейтингке қосылмайды." if S.lang == "Қазақша"
               else "* Бишкек: только 230 валидных дней (данные повреждены) — не ранжируется.")

elif page == "history":
    topbar(False)
    st.markdown(f'<div class="title">{L["hist_t"]}</div><div class="note">{L["hist_n"]}</div>', unsafe_allow_html=True)
    dmin, dmax = wf["date_local"].min().date(), wf["date_local"].max().date()
    day = st.date_input(L["pick"], date(2025, 1, 14), min_value=dmin, max_value=dmax, key="hist_day")
    sel = wf[wf["date_local"].dt.date == day]
    if not sel.empty:
        r0 = sel.iloc[0]
        oa, fa = r0["actual"] >= S.thr, r0["gbm"] >= S.thr
        outcome = "✅" if oa == fa else ("⚠️" if fa else "❌")
        tiles = [(L["obs"], f'{r0["actual"]:.0f}', CAT_TINT[cat_index(r0["actual"])]),
                 (L["ours"], f'{r0["gbm"]:.0f}', "#e3f2fd"), ("CAMS", f'{r0["cams"]:.0f}', "#efe7dc")]
        st.markdown('<div class="tiles">' + "".join(
            f'<div class="tile"><div class="ticon" style="background:{bg};font-size:15px;font-weight:900;color:#4a3f37">{outcome if k == 1 else ""}</div>'
            f'<div class="tval">{v}</div><div class="tlab">{lab}</div></div>' for k, (lab, v, bg) in enumerate(tiles)) + "</div>",
            unsafe_allow_html=True)
    win = wf[(wf["date_local"] >= pd.Timestamp(day) - pd.Timedelta(days=21)) & (wf["date_local"] <= pd.Timestamp(day) + pd.Timedelta(days=21))]
    long = win.melt(id_vars="date_local", value_vars=["actual", "gbm", "cams"], var_name="s", value_name="v")
    names = {"actual": L["obs"], "gbm": L["ours"], "cams": "CAMS"}
    long["s"] = long["s"].map(names)
    chart = (alt.Chart(long).mark_line(strokeWidth=3, interpolate="monotone").encode(
        x=alt.X("date_local:T", title=None, axis=alt.Axis(format="%d %b", labelColor="#9b8f84", grid=False)),
        y=alt.Y("v:Q", title=None, axis=alt.Axis(labelColor="#9b8f84", gridColor="#f1ebe3")),
        color=alt.Color("s:N", scale=alt.Scale(domain=list(names.values()), range=["#f39462", "#36b3a8", "#c4b8ad"]),
                        legend=alt.Legend(orient="top", title=None, labelColor="#6b5f55")),
        tooltip=[alt.Tooltip("date_local:T", title=""), "s:N", alt.Tooltip("v:Q", format=".0f")])
             + alt.Chart(pd.DataFrame({"y": [S.thr]})).mark_rule(strokeDash=[5, 4], color="#e8615b").encode(y="y:Q")
             + alt.Chart(pd.DataFrame({"d": [pd.Timestamp(day)]})).mark_rule(color="#f6bf3c", strokeWidth=2).encode(x="d:T"))
    with st.container(key="hist_card"):
        st.altair_chart(chart.properties(height=230, background="transparent").configure_view(stroke=None), width="stretch")
    at, ap, ac = wf["actual"] >= S.thr, wf["gbm"] >= S.thr, wf["cams"] >= S.thr
    st.markdown('<div class="tiles">' + "".join(
        f'<div class="tile"><div class="tval">{v}</div><div class="tlab">{lab}</div></div>' for lab, v in [
            (L["caught"], f'{(at & ap).sum() / max(at.sum(), 1):.0%}'),
            (L["right"], f'{(at & ap).sum() / max(ap.sum(), 1):.0%}'),
            (L["cams_c"], f'{(at & ac).sum() / max(at.sum(), 1):.0%}')]) + "</div>", unsafe_allow_html=True)

else:  # settings
    st.markdown(f'<div class="title">{L["set_t"]}</div>', unsafe_allow_html=True)
    with st.container(key="set_card1"):
        keep(L["lang"], "lang", st.radio, options=list(T), horizontal=True)
        keep(L["thr"], "thr", st.slider, min_value=25.0, max_value=55.5, step=0.5)
    st.markdown(f'<div class="note" style="margin-top:12px"><b>{L["recent"]}</b><br>{L["recent_n"]}</div>', unsafe_allow_html=True)
    with st.container(key="set_card2"):
        for pair in [(("today", "pm0"), ("yday", "pm1")), (("d2", "pm2"), ("w7", "pm7"))]:
            for col_, (lab, k) in zip(st.columns(2), pair):
                with col_:
                    keep(L[lab], k, st.number_input, min_value=0.0, max_value=500.0, step=1.0)
        with st.expander(L["adv"]):
            keep(L["peak"], "pmax", st.number_input, min_value=0.0, max_value=1000.0, step=1.0)
            keep(L["eve"], "peve", st.number_input, min_value=0.0, max_value=1000.0, step=1.0)
    with st.container(key="set_card3"):
        with st.expander(L["wx"]):
            labels = {"temp_mean": "°C mean", "temp_min": "°C min", "wind_mean": "wind, m/s", "blh_mean": "mixing height, m",
                      "rh_mean": "humidity, %", "cloud_mean": "cloud, %", "precip_sum": "precip, mm", "snow_sum": "snow, cm",
                      "pressure_mean": "pressure, hPa", "cams_pm25": "CAMS PM2.5"}
            cols = st.columns(2)
            for n, (k, lab) in enumerate(labels.items()):
                with cols[n % 2]:
                    keep(lab, f"w_{k}", st.number_input, step=0.1)

    def refill():
        fresh = defaults_from_forecast()
        S.update(fresh)
        for k in fresh:
            S.pop("ui_" + k, None)

    st.button(L["reset"], on_click=refill, icon=":material/refresh:")
    st.caption(f"Model: gradient boosting, {bundle['n_train_days']} days ({bundle['trained_on'][0]} – {bundle['trained_on'][1]}). "
               "Data: OpenAQ (U.S. Embassy monitors) · Open-Meteo ERA5 & CAMS (CC BY 4.0). CSS 330.")


# ------------------------------------------------------------------ bottom navigation
def _nav_changed():
    if S.nav is None:
        S.nav = S.last_nav
    else:
        S.last_nav = S.nav


NAV = ["tomorrow", "outlook", "map", "history", "settings"]
ICONS = [":material/partly_cloudy_day:", ":material/calendar_month:", ":material/map:", ":material/history:", ":material/settings:"]
st.segmented_control("nav", NAV, key="nav", label_visibility="collapsed", on_change=_nav_changed,
                     format_func=lambda o: f"{ICONS[NAV.index(o)]} {L['nav'][NAV.index(o)]}")
