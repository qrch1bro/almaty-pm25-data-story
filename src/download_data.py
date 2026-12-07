"""
Step 0 - Download RAW data (no cleaning happens here).

Sources
-------
1. OpenAQ open data archive (AWS Open Data, public S3 bucket, no API key needed)
   https://openaq-data-archive.s3.amazonaws.com  ->  records/csv.gz/locationid=<id>/year=<y>/month=<m>/*.csv.gz
   One gzip CSV per station per day, hourly PM2.5 from U.S. Department of State
   "Diplomatic Post" reference monitors (originally distributed through AirNow).
2. Open-Meteo Historical Weather API (ERA5 / ERA5-Land reanalysis), CC BY 4.0
   https://archive-api.open-meteo.com/v1/archive
3. Open-Meteo Air Quality API (Copernicus CAMS global model), CC BY 4.0
   https://air-quality-api.open-meteo.com/v1/air-quality
   Used as an independent *model* estimate of PM2.5 to compare against the sensors.

Run:  python src/download_data.py          (about 3-6 minutes, ~5 MB)
Files are written to data/raw/ exactly as the servers return them.
"""
from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

START = date(2023, 9, 1)   # covers two full heating seasons (2023/24, 2024/25)
END = date(2025, 11, 14)   # last day the Almaty monitor appears in the archive

# OpenAQ location ids were found by probing the public archive (see README).
# lat/lon are the monitor coordinates reported inside the raw files.
# Bishkek is published twice in OpenAQ (two location ids, same monitor) - both are
# downloaded on purpose so the duplication can be detected and resolved in wrangling.
STATIONS = {
    "Almaty":   {"openaq_ids": [8876],       "lat": 43.252855, "lon": 76.931180, "country": "Kazakhstan"},
    "Bishkek":  {"openaq_ids": [8827, 8225], "lat": 42.827626, "lon": 74.583840, "country": "Kyrgyzstan"},
    "Tashkent": {"openaq_ids": [8881],       "lat": 41.367200, "lon": 69.272500, "country": "Uzbekistan"},
    "Dushanbe": {"openaq_ids": [8684],       "lat": 38.557671, "lon": 68.775917, "country": "Tajikistan"},
}

S3 = "https://openaq-data-archive.s3.amazonaws.com/"
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "css330-student-project/1.0 (educational use)"


def http_get(url: str, params: dict | None = None, retries: int = 4) -> requests.Response:
    for attempt in range(retries):
        try:
            r = SESSION.get(url, params=params, timeout=60)
            if r.status_code == 200:
                return r
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 ** attempt)
                continue
            r.raise_for_status()
        except requests.RequestException:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError(f"failed: {url} {params}")


# ---------------------------------------------------------------- OpenAQ
def list_openaq_keys(location_id: int) -> list[str]:
    """List every daily file of a station inside [START, END] (S3 ListObjectsV2 with paging)."""
    keys: list[str] = []
    for year in range(START.year, END.year + 1):
        token = None
        while True:
            params = {"list-type": "2", "prefix": f"records/csv.gz/locationid={location_id}/year={year}/"}
            if token:
                params["continuation-token"] = token
            xml = http_get(S3, params).text
            keys += re.findall(r"<Key>(.*?)</Key>", xml)
            m = re.search(r"<NextContinuationToken>(.*?)</NextContinuationToken>", xml)
            if not m:
                break
            token = m.group(1)
    out = []
    for k in keys:
        d = re.search(r"-(\d{8})\.csv\.gz$", k)
        if d and START.strftime("%Y%m%d") <= d.group(1) <= END.strftime("%Y%m%d"):
            out.append(k)
    return out


def download_openaq(city: str, location_id: int) -> int:
    dest_dir = RAW / "openaq" / f"{city.lower()}_{location_id}"
    dest_dir.mkdir(parents=True, exist_ok=True)
    keys = list_openaq_keys(location_id)

    def fetch(key: str) -> None:
        dest = dest_dir / key.rsplit("/", 1)[1]
        if not dest.exists():
            dest.write_bytes(http_get(S3 + key).content)

    with ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(fetch, keys))
    return len(keys)


# ---------------------------------------------------------------- Open-Meteo
WEATHER_VARS = [
    "temperature_2m", "relative_humidity_2m", "dew_point_2m", "precipitation", "snowfall",
    "surface_pressure", "cloud_cover", "wind_speed_10m", "wind_direction_10m",
    "boundary_layer_height",
]


def download_weather(city: str, lat: float, lon: float) -> None:
    params = {
        "latitude": lat, "longitude": lon,
        "start_date": START.isoformat(), "end_date": END.isoformat(),
        "hourly": ",".join(WEATHER_VARS),
        "timezone": "GMT",           # keep everything in UTC; local time is derived later
    }
    r = http_get("https://archive-api.open-meteo.com/v1/archive", params)
    (RAW / "weather" / f"{city.lower()}_weather.json").write_text(r.text, encoding="utf-8")


def download_cams(city: str, lat: float, lon: float) -> None:
    params = {
        "latitude": lat, "longitude": lon,
        "start_date": START.isoformat(), "end_date": END.isoformat(),
        "hourly": "pm2_5,pm10",
        "timezone": "GMT",
    }
    r = http_get("https://air-quality-api.open-meteo.com/v1/air-quality", params)
    (RAW / "cams" / f"{city.lower()}_cams.json").write_text(r.text, encoding="utf-8")


def main() -> None:
    for sub in ("openaq", "weather", "cams"):
        (RAW / sub).mkdir(parents=True, exist_ok=True)
    meta = {"start": START.isoformat(), "end": END.isoformat(), "stations": {}}
    for city, st in STATIONS.items():
        t0 = time.time()
        n = sum(download_openaq(city, loc_id) for loc_id in st["openaq_ids"])
        download_weather(city, st["lat"], st["lon"])
        time.sleep(1)  # be polite to the free API
        download_cams(city, st["lat"], st["lon"])
        meta["stations"][city] = {**st, "openaq_files": n}
        print(f"{city:9s} OpenAQ daily files: {n:4d}   weather+CAMS ok   ({time.time() - t0:.0f}s)")
    (RAW / "download_log.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("done ->", RAW)


if __name__ == "__main__":
    main()
