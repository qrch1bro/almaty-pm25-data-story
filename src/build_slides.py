"""Build the defence slide deck (slides/Almaty_PM25_slides.pptx). Run: python src/build_slides.py"""
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "outputs" / "figures"
OUT = ROOT / "slides" / "Almaty_PM25_slides.pptx"

INK = RGBColor(0x0B, 0x0B, 0x0B)
INK2 = RGBColor(0x52, 0x51, 0x4E)
MUTED = RGBColor(0x89, 0x87, 0x81)
ACCENT = RGBColor(0x2A, 0x78, 0xD6)
RED = RGBColor(0xD0, 0x3B, 0x3B)
BG = RGBColor(0xFC, 0xFC, 0xFB)
PANEL = RGBColor(0xF0, 0xEF, 0xEC)

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
W, H = prs.slide_width, prs.slide_height


def new_slide(title, kicker=None, notes=""):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = BG
    if kicker:
        tb = s.shapes.add_textbox(Inches(0.6), Inches(0.35), Inches(12), Inches(0.35))
        r = tb.text_frame.paragraphs[0].add_run()
        r.text = kicker.upper()
        r.font.size, r.font.bold, r.font.color.rgb = Pt(12), True, ACCENT
    tb = s.shapes.add_textbox(Inches(0.6), Inches(0.68), Inches(12.2), Inches(0.9))
    tf = tb.text_frame
    tf.word_wrap = True
    r = tf.paragraphs[0].add_run()
    r.text = title
    r.font.size, r.font.bold, r.font.color.rgb = Pt(28), True, INK
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def text(s, x, y, w, h, lines, size=16, color=INK2, bullet=True, spacing=6):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(spacing)
        bold = None
        if isinstance(line, tuple):
            bold, line = line
        if bullet:
            rb = p.add_run()
            rb.text = "•  "
            rb.font.size, rb.font.color.rgb = Pt(size), ACCENT
        if bold:
            rr = p.add_run()
            rr.text = bold
            rr.font.size, rr.font.bold, rr.font.color.rgb = Pt(size), True, INK
        r = p.add_run()
        r.text = line
        r.font.size, r.font.color.rgb = Pt(size), color
    return tb


def picture(s, name, x, y, w=None, h=None):
    kw = {}
    if w:
        kw["width"] = Inches(w)
    if h:
        kw["height"] = Inches(h)
    return s.shapes.add_picture(str(FIG / name), Inches(x), Inches(y), **kw)


def stat(s, x, y, value, label, color=INK, w=2.9):
    box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(1.45))
    box.fill.solid()
    box.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    box.line.color.rgb = RGBColor(0xE1, 0xE0, 0xD9)
    box.adjustments[0] = 0.08
    tf = box.text_frame
    tf.margin_left = Inches(0.18)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    r = p.add_run()
    r.text = value
    r.font.size, r.font.bold, r.font.color.rgb = Pt(30), True, color
    p2 = tf.add_paragraph()
    p2.alignment = PP_ALIGN.LEFT
    r2 = p2.add_run()
    r2.text = label
    r2.font.size, r2.font.color.rgb = Pt(12), INK2


def footer(s, txt):
    tb = s.shapes.add_textbox(Inches(0.6), Inches(7.0), Inches(12), Inches(0.3))
    r = tb.text_frame.paragraphs[0].add_run()
    r.text = txt
    r.font.size, r.font.color.rgb = Pt(10), MUTED


# 1 ----------------------------------------------------------------- title
s = prs.slides.add_slide(BLANK)
s.background.fill.solid()
s.background.fill.fore_color.rgb = BG
band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.25), H)
band.fill.solid(); band.fill.fore_color.rgb = ACCENT; band.line.fill.background()
text(s, 0.9, 1.6, 11.5, 2.2, ["When is Almaty’s air dangerous —", "and can we warn residents a day ahead?"],
     size=40, color=INK, bullet=False, spacing=2)
text(s, 0.9, 3.9, 11, 1.2, ["From raw sensor files to a next-day PM2.5 alert · CSS 330 Final Project",
                            "Audience: Almaty Department of Ecology & Environment and a residents’ air-alert service"],
     size=18, bullet=False)
text(s, 0.9, 5.6, 11, 0.8, ["Team: [Student 1] · [Student 2] · [Student 3]   |   December 2026"], size=14, color=MUTED, bullet=False)
s.notes_slide.notes_text_frame.text = ("Speaker 1 (≈1 min). Hook: every winter Almaty disappears in smog, but residents "
    "find out only when it is already there. Our question for the Ecology Department: when is it dangerous, why, and can "
    "we warn people one day ahead?")

# 2 ----------------------------------------------------------------- question
s = new_slide("Four questions for the Department of Ecology", "The question",
              "Speaker 1. Explain thresholds: WHO 24-h guideline 15; alert = US EPA 'unhealthy for sensitive groups' 35.5.")
text(s, 0.6, 1.8, 6.3, 4.5, [("1  How bad? ", "Almaty vs. Bishkek, Tashkent, Dushanbe"),
                             ("2  When? ", "season, month, hour of day, weekday"),
                             ("3  Why? ", "temperature, wind, mixing height, precipitation"),
                             ("4  Can we warn a day ahead? ", "local model vs. free global forecast")], size=20)
stat(s, 7.6, 1.9, "15 µg/m³", "WHO 24-hour guideline (2021)", w=4.8)
stat(s, 7.6, 3.55, "≥ 35.5 µg/m³", "Alert day = US EPA ‘unhealthy for sensitive groups’ or worse", RED, w=4.8)
text(s, 7.6, 5.3, 4.9, 1.2, ["Why we chose it: a real, local, every-winter problem with open hourly data."],
     size=14, bullet=False)

# 3 ----------------------------------------------------------------- data
s = new_slide("Three open sources, joined on city + hour (UTC)", "Raw data",
              "Speaker 1. OpenAQ API needs a key now, so we read the public S3 archive and found station ids by probing it. "
              "Same reference instruments (U.S. Embassy BAM monitors) in all four capitals → fair comparison.")
for i, (head, body) in enumerate([
        ("OpenAQ archive (AWS S3)", "Hourly PM2.5, U.S. Embassy reference monitors\n3,048 daily gzip CSV files · 84,746 rows\nAlmaty · Bishkek · Tashkent · Dushanbe"),
        ("Open-Meteo · ERA5", "Hourly temperature, humidity, wind,\nprecipitation, snow, pressure, cloud,\nboundary-layer (mixing) height · CC BY 4.0"),
        ("Open-Meteo · Copernicus CAMS", "Hourly modelled PM2.5 at the same points —\nthe forecast free apps show\nCC BY 4.0")]):
    x = 0.6 + i * 4.15
    box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(1.9), Inches(3.9), Inches(2.6))
    box.fill.solid(); box.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    box.line.color.rgb = RGBColor(0xE1, 0xE0, 0xD9); box.adjustments[0] = 0.06
    tf = box.text_frame; tf.word_wrap = True; tf.margin_left = Inches(0.2)
    r = tf.paragraphs[0].add_run(); r.text = head; r.font.size, r.font.bold, r.font.color.rgb = Pt(17), True, ACCENT
    for line in body.split("\n"):
        p = tf.add_paragraph(); r = p.add_run(); r.text = line; r.font.size, r.font.color.rgb = Pt(13), INK2
text(s, 0.6, 4.9, 12, 1.6, ["Period: 1 Sep 2023 – 14 Nov 2025 (two full heating seasons). Common window for city comparison: until 3 Mar 2025 (State Dept feeds stop).",
                            "Pipeline: download_data.py → 01 wrangling → 02 analysis → 03 model → Power BI. One command: python run_all.py"], size=15)

# 4 ----------------------------------------------------------------- wrangling
s = new_slide("What was wrong in the raw data — and what we did", "Wrangling",
              "Speaker 1. Walk through the table quickly; stress the two non-obvious problems on the next slide.")
rows = [("Ozone (ppm) mixed with PM2.5 in Tashkent files", "12,968 rows", "kept PM2.5 only"),
        ("−999 ‘no data’ code (means became negative)", "2,784", "→ missing"),
        ("Small negatives (instrument noise)", "1,045", "→ 0"),
        ("Bishkek: corrupt decimal readings (~1 µg/m³)", "6,619", "→ missing"),
        ("Mixed UTC offsets; Almaty UTC+6→+5 relabelled late", "214 h", "UTC + IANA tz"),
        ("Same Bishkek monitor published twice", "376 h", "merged"),
        ("One-hour glitches (19 → 967 → 7)", "13", "Hampel filter"),
        ("Missing hours / incomplete days", "463 days", "≥ 18 h rule"),
        ("Wind km/h; BLH gap Jan–Jun 2024", "4,368 h", "m/s; NaN + flag")]
tbl = s.shapes.add_table(len(rows) + 1, 3, Inches(0.6), Inches(1.75), Inches(12.1), Inches(4.9)).table
for j, (h, w) in enumerate([("Problem", 7.4), ("Size", 1.9), ("Fix", 2.8)]):
    tbl.columns[j].width = Inches(w)
    c = tbl.cell(0, j); c.text = h
    c.text_frame.paragraphs[0].runs[0].font.size = Pt(14); c.text_frame.paragraphs[0].runs[0].font.bold = True
for i, row in enumerate(rows, start=1):
    for j, v in enumerate(row):
        c = tbl.cell(i, j); c.text = v
        c.text_frame.paragraphs[0].runs[0].font.size = Pt(13)
footer(s, "Every step is logged in data/processed/wrangling_log.csv · Almaty 96.7 % valid hours, Bishkek only 63 %")

# 5 ----------------------------------------------------------------- hidden problems
s = new_slide("Two hidden problems we had to prove", "Wrangling",
              "Speaker 1. (1) Bishkek decimals: impossible values interleaved with normal ones; no other monitor has decimals. "
              "(2) Time zone: New-Year fireworks at 00:00 local appear at midnight in our cleaned data → timestamps correct.")
picture(s, "w01_bishkek_decimal_readings.png", 0.6, 1.8, w=6.2)
text(s, 0.6, 4.6, 6.2, 2, ["Bishkek: 1/3 of readings are decimals with median 1.1 µg/m³ even in winter smog → flagged corrupt."], size=14)
text(s, 7.2, 1.9, 5.6, 4.5, [("Time-zone check: ", "Kazakhstan moved to UTC+5 on 1 Mar 2024; the feed relabelled on 9 Mar."),
                             ("Natural clock: ", "New-Year fireworks. Almaty 98 → 188 µg/m³ exactly at 00:00 on 1 Jan 2024."),
                             ("Conclusion: ", "no hidden shift — the unusual daily cycle (slide 8) is real.")], size=16)

# 6 ----------------------------------------------------------------- how bad
s = new_slide("Almaty: 1.9× the WHO guideline, 28 % alert days", "Q1 · How bad?",
              "Speaker 2. Kruskal–Wallis + Holm-corrected Mann–Whitney: Almaty significantly cleaner than Tashkent and Dushanbe. "
              "Do not rank Bishkek (230 valid days). Limit: one monitor ≠ city average.")
picture(s, "a01_aqi_share_by_city.png", 0.6, 1.75, w=7.6)
stat(s, 8.7, 1.8, "29 µg/m³", "Almaty mean, Sep 2023 – Mar 2025")
stat(s, 8.7, 3.4, "28 %", "of days are alert days (≥ 35.5)", RED)
stat(s, 8.7, 5.0, "p < 10⁻⁶⁰", "Kruskal–Wallis: cities differ")

# 7 ----------------------------------------------------------------- when
s = new_slide("Every alert day falls in the heating season", "Q2 · When?",
              "Speaker 2. 157 of 157 alert days between 15 Oct and 15 Apr; 40 % of heating-season days are alert days. "
              "Weekend vs weekday p = 0.79 → heating, not commuter traffic.")
picture(s, "a02_almaty_timeseries.png", 0.6, 1.7, w=7.9)
picture(s, "a03_pivot_month_hour.png", 8.6, 1.7, w=4.4)
text(s, 0.6, 4.7, 12.2, 2, [("157 / 157 ", "alert days in the heating season · mean 37.9 vs 12.3 µg/m³"),
                            ("Weekends are not cleaner ", "(p = 0.79) → heating, not traffic, drives winter smog"),
                            ("Pivot (right): ", "December–February middays are the danger zone at this monitor")], size=16)

# 8 ----------------------------------------------------------------- valley breeze
s = new_slide("A surprise: the smog arrives at midday — carried uphill", "Q2 · When?",
              "Speaker 2. Flat Tashkent peaks at night; Almaty's foothill monitor peaks 12–17 h. ERA5 wind turns northerly "
              "(uphill) at midday; PM2.5 ≈ 50 with N/NW wind vs ≈ 29 with S/SE. Supported, not proven (coarse grid).")
picture(s, "a10_valley_breeze.png", 0.6, 1.7, w=7.4)
text(s, 8.3, 1.9, 4.6, 4.8, [("Monitor ", "sits in the southern foothills (~900 m)."),
                             ("By day ", "the valley breeze blows from the north and lifts smoke from the lower city."),
                             ("At night ", "mountain air drains down and ventilates the foothills."),
                             ("So what? ", "the lower city probably suffers in the evening — one monitor is not enough.")], size=16)

# 9 ----------------------------------------------------------------- why
s = new_slide("Cold, calm days with a shallow mixing layer", "Q3 · Why?",
              "Speaker 2. Spearman: BLH −0.71, min temp −0.71, wind −0.30. Pivot shows interaction. Correlation ≠ causation; "
              "temperature, BLH and heating move together → regression on next slide.")
picture(s, "a07_pivot_temp_wind_alert.png", 0.6, 1.7, w=6.2)
picture(s, "a06_weather_scatter.png", 7.0, 1.9, w=5.9)
text(s, 7.0, 4.3, 5.9, 2.4, [("Spearman ρ: ", "mixing height −0.71, temperature −0.70, wind −0.30, pressure +0.40"),
                             ("Below −5 °C ", "most days are alert days; above +15 °C none are")], size=15)

# 10 ---------------------------------------------------------------- tests + regression
s = new_slide("Statistics: the effects are real and sizeable", "Q4 · Tests & regression",
              "Speaker 2. Welch on log PM, weekly-means check for autocorrelation; chi-square weak (V=0.10); OLS with "
              "Newey–West errors, R²=0.61. Model B with BLH: cold and wind act through the mixing layer.")
stat(s, 0.6, 1.8, "2.6×", "heating vs non-heating geometric mean (CI 2.4–2.8); weekly-means p ≈ 10⁻²²", w=3.9)
stat(s, 4.7, 1.8, "1.4×", "calm days more often alert days (χ² p = 0.04, V = 0.10 — weak)", w=3.9)
stat(s, 8.8, 1.8, "R² 0.61", "OLS on log PM2.5, Newey–West errors, n = 777", w=3.9)
rows = [("5 °C colder", "+23 %", "+18 … +29 %"), ("+1 m/s wind", "−10 %", "−18 … −1 %"), ("rain / snow day", "−27 %", "−35 … −18 %"),
        ("heating season (beyond temperature)", "+36 %", "+17 … +59 %"), ("weekend", "+3 % (n.s.)", "−4 … +10 %"),
        ("mixing height × 2 (Model B)", "−13 %", "−18 … −8 %")]
tbl = s.shapes.add_table(len(rows) + 1, 3, Inches(0.6), Inches(3.55), Inches(8), Inches(3.2)).table
for j, (h, w) in enumerate([("Factor (others fixed)", 4.2), ("Effect on PM2.5", 1.8), ("95 % CI", 2.0)]):
    tbl.columns[j].width = Inches(w); c = tbl.cell(0, j); c.text = h
    c.text_frame.paragraphs[0].runs[0].font.size = Pt(14); c.text_frame.paragraphs[0].runs[0].font.bold = True
for i, row in enumerate(rows, 1):
    for j, v in enumerate(row):
        c = tbl.cell(i, j); c.text = v; c.text_frame.paragraphs[0].runs[0].font.size = Pt(13)
text(s, 8.9, 3.6, 3.9, 3.2, ["Checks: residuals ≈ normal (log), VIF ≤ 5, Durbin–Watson 1.1 → HAC errors.",
                             "Association, not causation."], size=14)

# 11 ---------------------------------------------------------------- model design
s = new_slide("Advanced: a next-day alert model, validated like real life", "Q5 · Forecast",
              "Speaker 3. Why boosting: non-linear interactions (cold AND calm), handles BLH gap natively. "
              "Walk-forward: never trains on the future. Limitation: ERA5 = perfect weather forecast.")
text(s, 0.6, 1.8, 6.2, 5, [("Target: ", "tomorrow’s daily mean PM2.5 in Almaty"),
                           ("Inputs: ", "today’s & recent PM2.5, tomorrow’s weather, calendar, CAMS value"),
                           ("Baselines: ", "persistence · monthly climatology · CAMS global model · ridge regression"),
                           ("Improved: ", "histogram gradient boosting (log target)"),
                           ("Validation: ", "walk-forward — each month Oct 2024 → Nov 2025 predicted by a model trained only on earlier days (396 unseen days)")], size=16)
picture(s, "m01_model_mae.png", 7.0, 1.9, w=5.9)
footer(s, "Limitation: ERA5 reanalysis is used as a perfect weather forecast — real-world skill will be lower.")

# 12 ---------------------------------------------------------------- model results
s = new_slide("85 % of dangerous days caught — CAMS catches 43 %", "Q5 · Results",
              "Speaker 3. MAE 8.0 vs 9.8 persistence (−18 %); heating season 12.3 vs 15.2 vs 16.8. Without weather recall 64 %. "
              "Threshold is a policy choice: 30 µg/m³ → 91 % recall, 68 % precision. Ridge close (F1 0.79).")
picture(s, "m02_forecast_vs_observed.png", 0.6, 1.7, w=8.3)
stat(s, 9.2, 1.75, "85 %", "alert days caught (74 / 87); 76 % of warnings right", ACCENT, w=3.6)
stat(s, 9.2, 3.35, "−18 %", "error vs ‘tomorrow = today’ (MAE 8.0 vs 9.8)", w=3.6)
stat(s, 9.2, 4.95, "64 %", "recall without weather inputs → weather is key", RED, w=3.6)
text(s, 0.6, 4.95, 8.3, 1.8, [("Anomaly detection: ", "6 days 2.3–3× dirtier than predicted, mostly outside the heating season → other sources to investigate (dust, fires, waste burning)")], size=14)

# 13 ---------------------------------------------------------------- dashboard
s = new_slide("Power BI dashboard: three linked views", "Dashboard",
              "Speaker 2. Live demo: change city/season slicers on page 1; hover the heat-map on page 2; show alert outcomes on page 3.")
picture(s, "dashboard_page1.png", 0.6, 1.7, w=6.1)
picture(s, "dashboard_page3.png", 6.9, 1.7, w=6.1)
text(s, 0.6, 5.3, 12.2, 1.5, ["1 Overview — slicers, KPI cards, trend, AQI share, monthly profile   ·   2 Almaty: when & why — heat-map, scatter, findings   ·   3 Forecast & alerts — model KPIs, forecast vs observed, outcomes, baselines"], size=14, bullet=False)

# 13b --------------------------------------------------------------- small app
s = new_slide("Small app: Almaty Air Alert — the model in residents’ hands", "Small app",
              "Speaker 3. Live demo: python -m streamlit run app/app.py (open on a phone-width window). Tomorrow: live "
              "weather + CAMS from Open-Meteo, the cloud mascot changes mood and colour with the AQI category, 80 % range and "
              "chance of an alert day come from the real walk-forward errors, advice in Kazakh / Russian / English. "
              "3 days: recursive outlook, wider ranges. Map: the four capitals from our cleaned data. History: replay of "
              "unseen test days; the threshold in Settings recomputes recall and precision.")
picture(s, "app_triptych.png", 0.5, 1.65, w=9.5)
text(s, 10.25, 1.8, 2.9, 5.0, [("Tomorrow: ", "PM2.5, AQI mood mascot, 80 % range, chance of alert, advice"),
                               ("3 days: ", "recursive outlook, wider ranges"),
                               ("Map: ", "4 capitals from our cleaned data"),
                               ("History / Settings: ", "replay unseen days; language, threshold, inputs"),
                               ("Languages: ", "Kazakh · Russian · English")], size=13)
footer(s, "Streamlit · live Open-Meteo weather + CAMS · same features as notebook 03 · model refitted on all 768 days · "
          "example run on 7 Dec 2026: 67 µg/m³ for 8 Dec vs 30 from CAMS")

# 14 ---------------------------------------------------------------- recommendations
s = new_slide("Recommendations for the Department of Ecology", "Story",
              "Speaker 3. End with action. Each recommendation maps to one finding.")
text(s, 0.6, 1.8, 12.2, 5, [("Launch a winter alert service (15 Oct – 15 Apr): ", "local model + official weather forecast; generic global-model apps miss 3 of 4 dangerous days."),
                            ("Set the threshold deliberately: ", "warn sensitive groups at a forecast ≈ 30 µg/m³ (91 % of alert days caught)."),
                            ("Target heating emissions: ", "cold, still, high-pressure days trigger smog; weekends are not cleaner — focus on stoves and coal."),
                            ("Expand monitoring: ", "the foothill monitor sees midday uphill transport; add monitors in the lower northern districts.")], size=19, spacing=14)

# 15 ---------------------------------------------------------------- limits
s = new_slide("Limits — and what we would do next", "Honesty",
              "Speaker 3. Be ready for Q&A on each limit.")
text(s, 0.6, 1.8, 6, 5, ["ERA5 used as a perfect weather forecast", "Only two winters; one monitor per city",
                         "U.S. Embassy feeds partly stopped in March 2025", "Bishkek data heavily corrupted",
                         "Coarse ERA5 grid in mountain terrain; BLH gap (H1 2024)", "Correlation / regression ≠ causation"], size=17)
text(s, 7.0, 1.8, 5.8, 5, [("Next: ", "use archived 1-day weather forecasts to test real skill"),
                           ("Next: ", "add Kazhydromet / low-cost sensors in the lower city"),
                           ("Next: ", "hourly (not daily) alerts for outdoor activity")], size=17)

# 16 ---------------------------------------------------------------- thanks
s = new_slide("Thank you — questions?", "Q&A",
              "All: who explains what — Speaker 1 data & wrangling, Speaker 2 analysis & dashboard, Speaker 3 model & recommendations.")
text(s, 0.6, 2.0, 12, 3, ["Reproduce: python run_all.py --download  (≈ 6 min)",
                          "Repository: notebooks/, src/, app/, data/, dashboard/, report/, slides/",
                          "App: python -m streamlit run app/app.py",
                          "Sources: OpenAQ / U.S. State Dept · Open-Meteo (ERA5, CAMS) — CC BY 4.0"], size=18)

OUT.parent.mkdir(parents=True, exist_ok=True)
prs.save(OUT)
print("saved", OUT, "slides:", len(prs.slides))
