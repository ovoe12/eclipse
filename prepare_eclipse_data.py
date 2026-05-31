from __future__ import annotations

import json
import math
import os
import statistics
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"


def utc_dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


REGIONS = [
    {
        "id": "charleston",
        "label": "Charleston, South Carolina",
        "short_label": "Charleston",
        "station": "NOAA CO-OPS 8665530 Charleston, SC",
        "sea_level_source": "NOAA CO-OPS hourly_height, datum=MSL, metric",
        "sea_level_source_url": "https://api.tidesandcurrents.noaa.gov/api/prod/",
        "latitude": 32.780,
        "longitude": -79.925,
        "start_date": "2017-08-14",
        "end_date": "2017-08-28",
        "local_offset_hours": -4,
        "local_tz": "EDT",
        "eclipse_local_date": "2017-08-21",
        "eclipse_start_utc": "2017-08-21T17:16:43Z",
        "eclipse_total_start_utc": "2017-08-21T18:46:12Z",
        "eclipse_max_utc": "2017-08-21T18:46:57Z",
        "eclipse_total_end_utc": "2017-08-21T18:47:43Z",
        "eclipse_end_utc": "2017-08-21T20:09:50Z",
        "eclipse_time_source": "Charleston local circumstance table for the 2017 total solar eclipse.",
        "eclipse_time_source_url": "https://en.wikipedia.org/wiki/Solar_eclipse_of_August_21%2C_2017",
    },
    {
        "id": "cornwall",
        "label": "Cornwall, United Kingdom",
        "short_label": "Cornwall / Newlyn",
        "station": "UHSLC 294 Newlyn, Cornwall",
        "sea_level_source": "UHSLC research-quality hourly Newlyn CSV",
        "sea_level_source_url": "https://uhslc.soest.hawaii.edu/data/csv/rqds/atlantic/hourly/h294a.csv",
        "latitude": 50.103,
        "longitude": -5.542833,
        "start_date": "1999-08-04",
        "end_date": "1999-08-18",
        "local_offset_hours": 1,
        "local_tz": "BST",
        "eclipse_local_date": "1999-08-11",
        "eclipse_start_utc": "1999-08-11T08:58:24Z",
        "eclipse_total_start_utc": "1999-08-11T10:13:02Z",
        "eclipse_max_utc": "1999-08-11T10:13:53Z",
        "eclipse_total_end_utc": "1999-08-11T10:14:44Z",
        "eclipse_end_utc": "1999-08-11T11:34:05Z",
        "eclipse_time_source": "Cornwall represented by the Newlyn tide gauge; timing is based on NASA RP1398 local circumstances and the southwest England eclipse path.",
        "eclipse_time_source_url": "https://eclipse.gsfc.nasa.gov/SEmono/TSE1999/T99LCIndex.html",
    },
]


def fetch_text(url: str, cache_name: str) -> str:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = CACHE_DIR / cache_name
    if cache_path.exists():
        return cache_path.read_text(encoding="utf-8")

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "CodexEclipseSeaLevelAnalysis/1.0 (educational use)",
        },
    )
    with urllib.request.urlopen(req, timeout=45) as response:
        content = response.read().decode("utf-8")
    cache_path.write_text(content, encoding="utf-8")
    return content


def fetch_json(url: str, cache_name: str) -> dict:
    return json.loads(fetch_text(url, cache_name))


def noaa_hourly_heights(region: dict) -> list[dict]:
    params = {
        "begin_date": region["start_date"].replace("-", ""),
        "end_date": region["end_date"].replace("-", ""),
        "station": "8665530",
        "product": "hourly_height",
        "datum": "MSL",
        "time_zone": "gmt",
        "units": "metric",
        "application": "Codex_Eclipse_Analysis",
        "format": "json",
    }
    url = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?" + urllib.parse.urlencode(params)
    payload = fetch_json(url, "noaa_charleston_hourly_height_20170814_20170828.json")
    if "data" not in payload:
        raise RuntimeError(f"NOAA response did not include data: {payload}")

    rows = []
    for item in payload["data"]:
        value = parse_float(item.get("v"))
        if value is None:
            continue
        rows.append(
            {
                "utc": datetime.strptime(item["t"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc),
                "sea_level_m": value,
            }
        )
    return rows


def uhslc_newlyn_hourly(region: dict) -> list[dict]:
    start = datetime.fromisoformat(region["start_date"]).replace(tzinfo=timezone.utc)
    end = datetime.fromisoformat(region["end_date"]).replace(tzinfo=timezone.utc) + timedelta(days=1)
    url = region["sea_level_source_url"]
    text = fetch_text(url, "uhslc_newlyn_h294a.csv")

    rows = []
    for line in text.splitlines():
        parts = line.split(",")
        if len(parts) < 5:
            continue
        year, month, day, hour = map(int, parts[:4])
        value = parse_float(parts[4])
        if value is None or value <= -30000:
            continue
        stamp = datetime(year, month, day, hour, tzinfo=timezone.utc)
        if stamp < start:
            continue
        if stamp >= end:
            break
        rows.append(
            {
                "utc": stamp,
                "sea_level_m": value / 1000.0,
            }
        )
    return rows


def open_meteo_wind(region: dict) -> dict[str, float]:
    params = {
        "latitude": region["latitude"],
        "longitude": region["longitude"],
        "start_date": region["start_date"],
        "end_date": region["end_date"],
        "hourly": "wind_speed_10m",
        "wind_speed_unit": "ms",
        "timezone": "UTC",
        "models": "era5",
    }
    url = "https://archive-api.open-meteo.com/v1/archive?" + urllib.parse.urlencode(params)
    payload = fetch_json(url, f"open_meteo_{region['id']}_wind.json")
    hourly = payload.get("hourly", {})
    times = hourly.get("time", [])
    speeds = hourly.get("wind_speed_10m", [])
    if not times or not speeds:
        raise RuntimeError(f"Open-Meteo response did not include wind data for {region['id']}: {payload}")

    wind = {}
    for stamp, speed in zip(times, speeds):
        value = parse_float(speed)
        if value is None:
            continue
        wind[stamp.replace("T", " ")] = value
    return wind


def parse_float(value) -> float | None:
    if value is None:
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(out):
        return None
    return out


def format_local(stamp: datetime, region: dict) -> str:
    local = stamp + timedelta(hours=region["local_offset_hours"])
    return local.strftime("%Y-%m-%d %H:%M")


def overlap_fraction(row_start: datetime, window_start: datetime, window_end: datetime) -> float:
    row_end = row_start + timedelta(hours=1)
    overlap_start = max(row_start, window_start)
    overlap_end = min(row_end, window_end)
    seconds = (overlap_end - overlap_start).total_seconds()
    return max(0.0, min(1.0, seconds / 3600.0))


def rows_for_region(region: dict) -> list[dict]:
    sea_rows = noaa_hourly_heights(region) if region["id"] == "charleston" else uhslc_newlyn_hourly(region)
    wind_by_time = open_meteo_wind(region)
    sea_by_time = {row["utc"].strftime("%Y-%m-%d %H:%M"): row["sea_level_m"] for row in sea_rows}

    start_utc = datetime.fromisoformat(region["start_date"]).replace(tzinfo=timezone.utc)
    eclipse_start = utc_dt(region["eclipse_start_utc"])
    eclipse_max = utc_dt(region["eclipse_max_utc"])
    eclipse_end = utc_dt(region["eclipse_end_utc"])

    raw_rows = []
    for stamp_key in sorted(sea_by_time.keys()):
        wind = wind_by_time.get(stamp_key)
        if wind is None:
            continue
        stamp = datetime.strptime(stamp_key, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
        local_stamp = stamp + timedelta(hours=region["local_offset_hours"])
        period_type = "eclipse_day" if local_stamp.date().isoformat() == region["eclipse_local_date"] else "normal"
        raw_rows.append(
            {
                "region_id": region["id"],
                "region": region["label"],
                "station": region["station"],
                "utc": stamp,
                "datetime_utc": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "datetime_local": format_local(stamp, region),
                "local_tz": region["local_tz"],
                "local_hour": local_stamp.hour + local_stamp.minute / 60,
                "window_hour_index": (stamp - start_utc).total_seconds() / 3600,
                "eclipse_time_offset_hours": ((stamp + timedelta(minutes=30)) - eclipse_max).total_seconds() / 3600,
                "eclipse_overlap_fraction": overlap_fraction(stamp, eclipse_start, eclipse_end),
                "period_type": period_type,
                "sea_level_m": sea_by_time[stamp_key],
                "wind_speed_ms": wind,
            }
        )

    normal_levels = [row["sea_level_m"] for row in raw_rows if row["period_type"] == "normal"]
    if not normal_levels:
        raise RuntimeError(f"No normal sea-level rows for {region['id']}")
    normal_mean = statistics.mean(normal_levels)

    for row in raw_rows:
        row["sea_level_anomaly_m"] = row["sea_level_m"] - normal_mean
        row["in_eclipse_window"] = row["eclipse_overlap_fraction"] > 0
        row["sea_level_m"] = round(row["sea_level_m"], 4)
        row["sea_level_anomaly_m"] = round(row["sea_level_anomaly_m"], 4)
        row["wind_speed_ms"] = round(row["wind_speed_ms"], 3)
        row["local_hour"] = round(row["local_hour"], 3)
        row["window_hour_index"] = round(row["window_hour_index"], 3)
        row["eclipse_time_offset_hours"] = round(row["eclipse_time_offset_hours"], 3)
        row["eclipse_overlap_fraction"] = round(row["eclipse_overlap_fraction"], 3)
        del row["utc"]

    region["normal_mean_sea_level_m"] = round(normal_mean, 4)
    return raw_rows


def summarize(rows: list[dict]) -> dict:
    by_region = {}
    for region in REGIONS:
        region_rows = [row for row in rows if row["region_id"] == region["id"]]
        eclipse_rows = [row for row in region_rows if row["in_eclipse_window"]]
        by_region[region["id"]] = {
            "rows": len(region_rows),
            "normal_rows": sum(1 for row in region_rows if row["period_type"] == "normal"),
            "eclipse_day_rows": sum(1 for row in region_rows if row["period_type"] == "eclipse_day"),
            "eclipse_window_rows": len(eclipse_rows),
            "eclipse_window_mean_anomaly_m": round(statistics.mean([row["sea_level_anomaly_m"] for row in eclipse_rows]), 4)
            if eclipse_rows
            else None,
            "eclipse_window_mean_wind_ms": round(statistics.mean([row["wind_speed_ms"] for row in eclipse_rows]), 3)
            if eclipse_rows
            else None,
        }
    return {
        "row_count": len(rows),
        "eclipse_window_rows": sum(1 for row in rows if row["in_eclipse_window"]),
        "normal_rows": sum(1 for row in rows if row["period_type"] == "normal"),
        "by_region": by_region,
    }


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for region in REGIONS:
        rows.extend(rows_for_region(region))

    metadata = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "description": "Hourly sea-level anomaly and wind-speed data automatically collected for eclipse-window polynomial regression.",
        "sea_level_anomaly_definition": "sea_level_m minus the same-region mean sea level over normal days in the loaded window.",
        "wind_source": "Open-Meteo Historical Weather API, ERA5, wind_speed_10m, m/s",
        "wind_source_url": "https://open-meteo.com/en/docs/historical-weather-api",
        "regions": REGIONS,
        "summary": summarize(rows),
        "limitations": [
            "All analysis inputs are fetched by the script or derived from the source metadata; no user-supplied measurements are required.",
            "Cornwall is represented by the Newlyn tide gauge.",
            "Cornwall eclipse timing uses a nearby southwest England local-circumstances proxy because the tide-gauge record is hourly.",
            "The eclipse-window sample is small, so high-degree polynomial regression can overfit.",
            "The model does not include pressure, wind direction, storm surge, or harmonic tidal constituents.",
        ],
    }
    payload = {"metadata": metadata, "records": rows}

    json_path = DATA_DIR / "eclipse_analysis_data.json"
    js_path = DATA_DIR / "eclipse_data.js"
    json_text = json.dumps(payload, ensure_ascii=False, indent=2)
    json_path.write_text(json_text, encoding="utf-8")
    js_path.write_text("window.ECLIPSE_DATA = " + json_text + ";\n", encoding="utf-8")

    print(f"Wrote {json_path}")
    print(f"Wrote {js_path}")
    print(json.dumps(metadata["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
