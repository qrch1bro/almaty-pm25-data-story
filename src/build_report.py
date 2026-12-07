"""Build the short written report (report/report.docx) from the project outputs.

Run after the notebooks:  python src/build_report.py
"""
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "outputs" / "figures"
TAB = ROOT / "outputs" / "tables"
OUT = ROOT / "report" / "report.docx"

INK = RGBColor(0x0B, 0x0B, 0x0B)
MUTED = RGBColor(0x52, 0x51, 0x4E)
ACCENT = RGBColor(0x2A, 0x78, 0xD6)

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(1.9)
sec.top_margin = sec.bottom_margin = Cm(1.6)

st = doc.styles["Normal"]
st.font.name = "Calibri"
st.font.size = Pt(10)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
st.paragraph_format.space_after = Pt(3)
st.paragraph_format.line_spacing = 1.05
for name, size in [("Heading 1", 13), ("Heading 2", 11)]:
    h = doc.styles[name]
    h.font.name = "Calibri"
    h.font.size = Pt(size)
    h.font.bold = True
    h.font.color.rgb = ACCENT if name == "Heading 1" else INK
    h.paragraph_format.space_before = Pt(8 if name == "Heading 1" else 5)
    h.paragraph_format.space_after = Pt(2)


def para(text, bold_lead=None, size=None, italic=False, color=None, align=None):
    p = doc.add_paragraph()
    if bold_lead:
        r = p.add_run(bold_lead)
        r.bold = True
    r = p.add_run(text)
    r.italic = italic
    if size:
        for run in p.runs:
            run.font.size = Pt(size)
    if color:
        for run in p.runs:
            run.font.color.rgb = color
    if align:
        p.alignment = align
    return p


def bullet(text, bold_lead=None):
    p = doc.add_paragraph(style="List Bullet")
    if bold_lead:
        p.add_run(bold_lead).bold = True
    p.add_run(text)
    p.paragraph_format.space_after = Pt(1)
    return p


def shade(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def table(rows, header, widths=None, size=8.5):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        r = c.paragraphs[0].add_run(str(h))
        r.bold = True
        r.font.size = Pt(size)
        shade(c, "E8F0FB")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(str(v))
            r.font.size = Pt(size)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return t


def figures(paths_captions, width_cm):
    """Place 1-2 figures side by side with captions."""
    t = doc.add_table(rows=2, cols=len(paths_captions))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, (path, cap) in enumerate(paths_captions):
        c = t.rows[0].cells[i]
        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        c.paragraphs[0].add_run().add_picture(str(FIG / path), width=Cm(width_cm))
        cc = t.rows[1].cells[i]
        r = cc.paragraphs[0].add_run(cap)
        r.italic = True
        r.font.size = Pt(8)
        r.font.color.rgb = MUTED
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


# ------------------------------------------------------------------ title
p = doc.add_paragraph()
r = p.add_run("When is Almaty’s air dangerous — and can we warn residents a day ahead?")
r.bold = True
r.font.size = Pt(16)
r.font.color.rgb = INK
para("CSS 330 Data Wrangling and Visualization · Final project report · December 2026", size=9, color=MUTED)
para("Team: [Student 1 – data & wrangling] · [Student 2 – analysis & dashboard] · [Student 3 – model & story]", size=9, color=MUTED)
para("Audience: Almaty city Department of Ecology & Environment and a residents’ air-alert service. "
     "Code, data and dashboard: GitHub repository (README) — everything reruns with python run_all.py.",
     size=9, color=MUTED)

# ------------------------------------------------------------------ 1
doc.add_heading("1. Question and why it matters", level=1)
para("Every winter Almaty is covered by smog, yet residents only learn about it when it is already there. "
     "The Department needs to know (1) how bad the problem is compared with similar cities, (2) when dangerous days "
     "happen, (3) which weather conditions cause them, and (4) whether a dangerous day can be predicted one day "
     "ahead so that people with asthma, children and the elderly can be warned. We define an alert day as a daily "
     "mean PM2.5 ≥ 35.5 µg/m³ (US EPA “unhealthy for sensitive groups” or worse); the WHO 24-h guideline is 15 µg/m³.")

# ------------------------------------------------------------------ 2
doc.add_heading("2. Raw data (three open sources)", level=1)
table([
    ["OpenAQ open-data archive (AWS S3)", "Hourly PM2.5 from U.S. Embassy/Consulate reference (BAM) monitors in Almaty, Bishkek, Tashkent, Dushanbe; one gzip CSV per station-day (3,048 files, 84,746 rows)", "1 Sep 2023 – 14 Nov 2025", "Provider terms; U.S. Gov. data public domain"],
    ["Open-Meteo Historical Weather API (ERA5)", "Hourly temperature, humidity, wind, precipitation, snowfall, pressure, cloud, boundary-layer (mixing) height", "same", "CC BY 4.0"],
    ["Open-Meteo Air-Quality API (Copernicus CAMS)", "Hourly modelled PM2.5 at the same points — the kind of forecast free apps show", "same", "CC BY 4.0 (Copernicus)"],
], ["Source", "What we use", "Period", "Licence"], widths=[3.6, 8.4, 2.6, 2.8])
para("Join key: city + hour in UTC, aggregated to city + local calendar day. We chose U.S. Embassy monitors "
     "because they are identical reference instruments in all four capitals, so the cities are directly comparable. "
     "The OpenAQ API now requires a key, so we read the public archive directly and found the station ids by probing it.")

# ------------------------------------------------------------------ 3
doc.add_heading("3. Wrangling: what was wrong and what we did", level=1)
log = pd.read_csv(ROOT / "data" / "processed" / "wrangling_log.csv")
table([
    ["Ozone (ppm) rows mixed with PM2.5 (µg/m³) in Tashkent files", "12,968 rows", "kept PM2.5 only"],
    ["Everything stored as text; −999 “no data” code (made Bishkek/Tashkent means negative)", "2,784 values", "typed columns; −999 → missing"],
    ["Small negative values (BAM noise around zero)", "1,045 values", "set to 0 (not dropped, to avoid bias)"],
    ["Bishkek: one third of readings are decimals with median 1.1 µg/m³ even in winter smog; no other monitor reports decimals", "6,619 values", "flagged corrupt → missing"],
    ["Mixed UTC offsets; Almaty moved UTC+6 → UTC+5 on 1 Mar 2024, the feed relabelled only on 9 Mar", "214 h affected", "all times → UTC, local time from IANA tz; verified with New-Year fireworks spikes at midnight"],
    ["Same Bishkek monitor published twice (ids 8827/8225, 74 % identical, r = 0.93)", "376 h filled", "kept 8827, filled gaps from 8225"],
    ["Missing hours are absent rows; isolated one-hour spikes (e.g. 19 → 967 → 7 µg/m³)", "13 spikes", "complete hourly grid; Hampel-type spike filter"],
    ["Wind in km/h; boundary-layer height missing for Jan–Jun 2024 in the source archive", "4,368 h / city", "converted to m/s; gap kept as NaN + flag"],
    ["Incomplete days", "463 city-days", "daily mean only with ≥ 18 of 24 valid hours"],
], ["Problem in the raw data", "Size", "Fix"], widths=[9.6, 2.4, 5.4])
para("Result: Almaty 96.7 % valid hours (777 valid days), Dushanbe 94.0 %, Tashkent 87.9 %, Bishkek 63.1 %. The State "
     "Department feeds for Bishkek and Tashkent stop on 4 Mar 2025, so city comparisons use the common window "
     "1 Sep 2023 – 3 Mar 2025; Bishkek is reported with a caution flag. Every step is logged in "
     "data/processed/wrangling_log.csv.")

# ------------------------------------------------------------------ 4
doc.add_heading("4. Analysis", level=1)
doc.add_heading("Q1 · How bad is it?", level=2)
q1 = pd.read_csv(TAB / "q1_city_summary.csv")
table([[r.city, int(r.valid_days), r["mean"], r["median"], r.p90, f"{r.pct_days_above_WHO:.0f} %", f"{r.pct_alert_days:.0f} %"]
       for _, r in q1.iterrows()],
      ["City", "Valid days", "Mean", "Median", "P90", "Days > WHO", "Alert days"], widths=[2.6, 2, 1.8, 1.8, 1.8, 2.2, 2.2])
para("Almaty’s mean (29 µg/m³) is about 1.9× the WHO guideline and 28 % of days are alert days. Daily PM2.5 is "
     "skewed, so we compared cities with Kruskal–Wallis (H = 309, p < 10⁻⁶⁰) and Holm-corrected Mann–Whitney tests: "
     "Almaty is significantly cleaner than Tashkent and Dushanbe. Bishkek is not ranked (only 230 valid days). "
     "Limit: one monitor per city is not a city average.")

doc.add_heading("Q2 · When does it happen?", level=2)
figures([("a02_almaty_timeseries.png", "Fig. 1 – Almaty daily PM2.5 (shaded: heating season)"),
         ("a03_pivot_month_hour.png", "Fig. 2 – Pivot table month × hour (mean µg/m³)")], 8.4)
para("All 157 Almaty alert days fell in the heating season (15 Oct – 15 Apr): 40 % of heating-season days were alert "
     "days, mean 37.9 vs 12.3 µg/m³ outside it. Weekends are not cleaner (Mann–Whitney p = 0.79), so heating — not "
     "commuter traffic — drives winter smog. A surprise: the monitor peaks at 12:00–17:00, not in the evening as in "
     "flat Tashkent. The fireworks test ruled out a time-zone error; ERA5 shows the wind turning northerly (uphill) at "
     "midday, and hourly PM2.5 is ≈ 50 µg/m³ with N/NW wind vs ≈ 29 with S/SE wind (r = 0.70 across hours). "
     "The monitor sits in the southern foothills: the daytime valley breeze carries smoke up from the lower city.")

doc.add_heading("Q3–Q4 · Which weather, and is it real?", level=2)
figures([("a07_pivot_temp_wind_alert.png", "Fig. 3 – Chance of an alert day by temperature × wind"),
         ("a10_valley_breeze.png", "Fig. 4 – PM2.5 follows the northerly (uphill) wind")], 8.4)
para("Spearman correlations with daily PM2.5: mixing height −0.71, min. temperature −0.71, wind −0.30, humidity +0.45, "
     "pressure +0.40 (winter anticyclones). Tests: heating vs non-heating season — Welch t on log PM2.5, t = 24.9, "
     "geometric-mean ratio 2.6 (95 % bootstrap CI 2.4–2.8), still p ≈ 10⁻²² on weekly means (robust to "
     "autocorrelation). Chi-square: in winter, calm days (< 1.5 m/s) are alert days 44 % vs 32 % of the time — "
     "significant but weak (p = 0.04, Cramér’s V = 0.10).")
eff = pd.read_csv(TAB / "q4_regression_effects_modelA.csv")
table([[r.factor, f"{r['effect_%']:+.0f} %", f"{r['CI_low_%']:+.0f} … {r['CI_high_%']:+.0f} %", f"{r.p_value:.3f}"]
       for _, r in eff.iterrows()], ["Factor (others fixed)", "Effect on PM2.5", "95 % CI", "p"], widths=[5, 3, 4, 2])
para("OLS on log PM2.5 with Newey–West errors (R² = 0.61, n = 777). Adding mixing height (Model B): doubling it "
     "lowers PM2.5 by 13 %, the temperature effect shrinks to +16 % and wind becomes non-significant — cold and calm "
     "act through a shallow, trapped mixing layer. Checks: residuals ≈ normal on the log scale; VIF ≤ 5; "
     "Durbin–Watson 1.1 (handled with HAC errors). Association, not causation.")

# ------------------------------------------------------------------ 5
doc.add_heading("5. Advanced part: a next-day alert model", level=1)
para("The free global CAMS model follows the season (r = 0.68) but underestimates winter days by 12 µg/m³ and catches "
     "only 25 % of alert days over the whole period (43 % in the test year) — a ~40 km model cannot resolve Almaty’s basin. We therefore built a local forecast of "
     "tomorrow’s daily PM2.5 from today’s and recent PM2.5, tomorrow’s weather, calendar and the CAMS value. "
     "Baselines: persistence, monthly climatology, CAMS, ridge regression; improved model: histogram gradient boosting "
     "(log target; handles the BLH gap natively). Validation is walk-forward: for each month Oct 2024 – Nov 2025 the "
     "model is trained only on earlier days and predicts that month (396 unseen days).")
m = pd.read_csv(TAB / "m02_model_comparison_heating.csv", index_col=0)
m.index = [i[2:].strip() if not i[0].isascii() else i for i in m.index]
table([[i, f"{r.MAE:.1f}", f"{r.R2:.2f}", f"{r.alert_recall:.0%}", f"{r.alert_precision:.0%}", f"{r.alert_F1:.2f}"] for i, r in m.iterrows()],
      ["Model (heating-season test days)", "MAE", "R²", "Alert recall", "Precision", "F1"], widths=[6, 1.8, 1.6, 2.2, 2, 1.6])
figures([("m02_forecast_vs_observed.png", "Fig. 5 – Unseen 2024/25 winter: forecast vs observed vs CAMS")], 16)
para("Over all 396 test days the final model has MAE 8.0 µg/m³ (R² 0.72), 18 % better than persistence, and catches "
     "85 % of alert days (74 of 87) with 76 % precision. Removing the weather inputs drops recall to 64 %, so the "
     "weather forecast is the key ingredient. The alert threshold is a policy choice: warning at a forecast of "
     "30 µg/m³ catches 91 % of alert days at 68 % precision. Residual-based anomaly detection flags 6 days that were "
     "2.3–3× dirtier than predicted, mostly outside the heating season (13 Oct 2024, spring and June 2025) — "
     "candidates for non-heating sources (dust, fires, waste burning). Ridge regression is close (F1 0.79), so most of "
     "the gain comes from local data and the right inputs.")

# ------------------------------------------------------------------ 6
doc.add_heading("6. Dashboard (Power BI, 3 linked views) and small app", level=1)
para("(1) Overview — city / season / heating-year slicers, KPI cards (average, × WHO, % days above WHO, % alert days, "
     "worst day), daily trend by city, AQI-category share, monthly profile. (2) Almaty: when & why — month × hour "
     "heat-map, temperature–PM2.5 scatter by season, key findings. (3) Forecast & alerts — model KPIs, forecast vs "
     "observed vs CAMS, alert outcomes, baseline comparison, recommendations. File: dashboard/Almaty_PM25_dashboard.pbix.")
figures([("dashboard_page1.png", "Fig. 6 – Dashboard, overview page")], 15)

doc.add_heading("Small app: Almaty Air Alert (Streamlit)", level=2)
para("To put the model in residents’ hands we built a small mobile-style web app (app/app.py, run: python -m "
     "streamlit run app/app.py) with five pages in a bottom bar. Tomorrow fetches tomorrow’s weather and CAMS "
     "forecast from Open-Meteo and predicts tomorrow’s daily PM2.5 with the same features as notebook 03 "
     "(src/forecast_features.py; model refitted on all 768 days); a cloud mascot changes mood and colour with the AQI "
     "category, and the 80 % range and chance of an alert day are taken from the model’s real errors on the 396 "
     "walk-forward test days. 3 days adds a recursive outlook with wider ranges; Map shows the four capitals from our "
     "cleaned data; History replays unseen test days; Settings holds the language (Kazakh, Russian, English), the "
     "alert threshold and the inputs. Example run on 7 Dec 2026: 67 µg/m³ for 8 Dec (89 % chance of an alert day) vs "
     "30 µg/m³ from CAMS. Limitation: pre-filled PM2.5 inputs are CAMS estimates, not measurements.")
figures([("app_triptych.png", "Fig. 7 – App pages: tomorrow, 3-day outlook, map of the four capitals")], 15.5)

# ------------------------------------------------------------------ 7
doc.add_heading("7. Recommendations for the Department", level=1)
bullet("issue next-day warnings from 15 Oct to 15 Apr using a local model fed by the official weather forecast; "
       "do not rely on generic global-model apps, which miss 3 of 4 dangerous days.", "Launch a winter alert service: ")
bullet("warn at a forecast of ≈ 30 µg/m³ for sensitive groups (91 % of alert days caught).", "Set the threshold deliberately: ")
bullet("cold (< 0 °C), still, high-pressure days with a shallow mixing layer are the trigger; prioritise "
       "heating-emission controls (coal-to-gas, private-house stoves) — weekends are not cleaner.", "Target heating: ")
bullet("the single foothill monitor sees the midday uphill transport, while the lower city probably suffers in the "
       "evening; add monitors in the northern districts before city-wide decisions.", "Expand monitoring: ")

# ------------------------------------------------------------------ 8
doc.add_heading("8. Limitations", level=1)
para("Reanalysis weather is used as a perfect forecast (real skill will be lower); only two winters of history; one "
     "monitor per city; U.S. Embassy feeds partly stopped in March 2025; Bishkek data heavily corrupted; ERA5 cells are "
     "coarse in mountain terrain; the BLH gap (H1 2024); regression and correlations show association, not causation.")
para("Sources: OpenAQ (openaq.org, AWS Open Data registry), U.S. Department of State Air Quality Monitoring Program / "
     "AirNow; Open-Meteo (open-meteo.com) Historical Weather API — ERA5/ERA5-Land, Copernicus Climate Change Service; "
     "Open-Meteo Air-Quality API — Copernicus Atmosphere Monitoring Service (CAMS). AI tools were used for help; "
     "every step is documented in the notebooks.", size=8.5, color=MUTED)

OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUT)
print("saved", OUT)
