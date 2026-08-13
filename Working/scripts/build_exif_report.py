#!/usr/bin/env python3
"""
build_exif_report.py
--------------------
Adaptation of the Spatial_Report_Crafter process
(https://github.com/GetBack2Basics/Spatial_Report_Crafter) for the local
SpatialOlympics3 EXIF data.

The repo's pattern is:
  config JSON  ->  HTML template with {{PLACEHOLDER}} tokens  ->  python
  builder reads data, injects json via token replacement, writes HTML.

Here the "spatial backend" is the local EXIF CSVs (no Wherobots needed).
The builder:
  1. Loads configs/exif_report.json (title, basemaps, team colours, input CSV).
  2. Reads all_teams_exif.csv produced by extract_exif.py.
  3. Computes geotagged points, per-team summary, per-image detail + flags.
  4. Injects the computed JSON into the Leaflet template and writes HTML.

Usage (from Working/):
  python scripts/build_exif_report.py
  python scripts/build_exif_report.py --config configs/exif_report.json \
      --template templates/exif_report_template.html \
      --output SpatialOlympics3_EXIF_Report.html
"""

import os
import sys
import io
import json
import csv
import base64
import argparse
from datetime import datetime
from collections import OrderedDict

from PIL import Image
import pillow_heif

pillow_heif.register_heif_opener()  # enable .HEIC reading (Layer Slayers team)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))          # Working/scripts
WORKING_DIR = os.path.dirname(SCRIPT_DIR)                        # Working/
PROJECT_DIR = os.path.dirname(WORKING_DIR)                       # SpatialOlympics3/
DEFAULT_CONFIG = os.path.join(WORKING_DIR, "configs", "exif_report.json")
DEFAULT_TEMPLATE = os.path.join(WORKING_DIR, "templates", "exif_report_template.html")
DEFAULT_OUTPUT = os.path.join(WORKING_DIR, "output", "SpatialOlympics3_EXIF_Report.html")

sys.stdout.reconfigure(encoding="utf-8")

THUMB_SIZE = (320, 320)  # max (w,h) for embedded popups


def make_thumbnail(team, filename, input_root):
    """Return a base64 data-URI thumbnail of the source image, or '' if unreadable."""
    path = os.path.join(input_root, team, filename)
    try:
        with Image.open(path) as img:
            img = img.convert("RGB")
            img.thumbnail(THUMB_SIZE, Image.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=70)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/jpeg;base64,{b64}"
    except Exception:
        return ""


def to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def load_rows(csv_path):
    with open(csv_path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def flag_row(row):
    """Return a short flag string for a row, or '' if fine."""
    if row.get("exif_present") == "error":
        return "Unreadable (empty file)"
    has_gps = bool(row.get("gps_latitude")) and bool(row.get("gps_longitude"))
    if not has_gps:
        return "No GPS"
    if not row.get("date_time_original"):
        return "No timestamp"
    return ""


def parse_dt(s):
    """Parse an EXIF datetime string (YYYY:MM:DD HH:MM:SS) to a datetime, or None."""
    s = (s or "").strip()
    if not s:
        return None
    for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y:%m:%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def dataset_schemas(photos, images, teams):
    """Describe the in-browser queryable tables + their columns for the UI."""
    # The `thumbnail` field is a big base64 blob — useful for the Data List
    # rendering but meaningless in SQL, so it's hidden from the schema.
    hidden = {"thumbnail"}
    def cols(arr):
        return [c for c in (arr[0].keys() if arr else []) if c not in hidden]
    return [
        {"name": "photos", "label": "photos (geotagged, with thumbnail)",
         "columns": cols(photos)},
        {"name": "images", "label": "images (all usable, datetime-ordered)",
         "columns": cols(images)},
        {"name": "teams", "label": "teams (per-team summary)",
         "columns": cols(teams)},
    ]


def build_payload(rows, cfg):
    team_colors = cfg.get("team_colors", {})

    # Resolve the source picture folder (where original files live) — needed
    # for thumbnails.
    input_root = cfg.get("source_dir", "Input")
    if not os.path.isabs(input_root):
        input_root = os.path.join(WORKING_DIR, input_root)

    # ── Per-image records (exclude hard read errors) ────────────────
    records = []
    for r in rows:
        if r.get("exif_present") == "error":
            continue  # empty/unreadable placeholders kept in CSV only
        records.append({
            "team": r["team"],
            "filename": r["filename"],
            "make": r.get("make", ""),
            "model": r.get("model", ""),
            "date_time_original": r.get("date_time_original", ""),
            "gps_latitude": r.get("gps_latitude", ""),
            "gps_longitude": r.get("gps_longitude", ""),
            "thumbnail": make_thumbnail(r["team"], r["filename"], input_root),
            "flag": flag_row(r),
        })

    # Global sequence number, ordered by capture datetime (none -> last),
    # then team, then filename for a stable order.
    dt_max = datetime.max
    records.sort(key=lambda rec: (parse_dt(rec["date_time_original"]) or dt_max,
                                  rec["team"], rec["filename"]))
    for i, rec in enumerate(records, start=1):
        rec["seq"] = i

    # ── Geotagged photos (for map) — subset with valid coords ──────
    # Resolve the source picture folder (where original files live).
    input_root = cfg.get("source_dir", "Input")
    if not os.path.isabs(input_root):
        input_root = os.path.join(WORKING_DIR, input_root)
    photos = []
    for rec in records:
        lat = to_float(rec["gps_latitude"])
        lon = to_float(rec["gps_longitude"])
        if lat is None or lon is None:
            continue
        photos.append({
            "seq": rec["seq"],
            "team": rec["team"],
            "filename": rec["filename"],
            "make": rec["make"],
            "model": rec["model"],
            "date_time_original": rec["date_time_original"],
            "gps_latitude": lat,
            "gps_longitude": lon,
            "thumbnail": make_thumbnail(rec["team"], rec["filename"], input_root),
        })

    # ── Per-team summary ────────────────────────────────────────────
    teams = OrderedDict()
    for r in rows:
        t = r["team"]
        if t not in teams:
            teams[t] = {"team": t, "image_count": 0, "geotagged_count": 0,
                        "cameras": set(), "flag": ""}
        teams[t]["image_count"] += 1
        if to_float(r.get("gps_latitude")) is not None:
            teams[t]["geotagged_count"] += 1
        cam = " ".join(filter(None, [r.get("make", ""), r.get("model", "")])).strip()
        if cam:
            teams[t]["cameras"].add(cam)

    teams_list = []
    for t, d in teams.items():
        geotagged = d["geotagged_count"]
        count = d["image_count"]
        if count == 0:
            flag = "Empty submission"
            status = "Empty"
        elif geotagged == 0:
            flag = "No geotagged photos"
            status = "No GPS"
        else:
            flag = ""
            status = "OK"
        teams_list.append({
            "team": t,
            "image_count": count,
            "geotagged_count": geotagged,
            "cameras": ", ".join(sorted(d["cameras"])) if d["cameras"] else "",
            "status": status,
            "flag": flag,
        })

    images = records  # already sorted by datetime, with seq assigned
    return photos, teams_list, images


def main():
    parser = argparse.ArgumentParser(description="SpatialOlympics3 EXIF HTML report builder")
    parser.add_argument("--config", default=DEFAULT_CONFIG)
    parser.add_argument("--template", default=DEFAULT_TEMPLATE)
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    print(f"[1/5] Loading config: {args.config}")
    with open(args.config, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    input_csv = cfg.get("input_csv")
    # Resolve relative to the Working dir (config lives in configs/, so join
    # against WORKING_DIR rather than the config's own folder).
    if input_csv and not os.path.isabs(input_csv):
        input_csv = os.path.join(WORKING_DIR, input_csv)
    if not input_csv or not os.path.exists(input_csv):
        # Fall back to the working dir default.
        input_csv = os.path.join(WORKING_DIR, "data", "all_teams_exif.csv")
    print(f"[2/5] Reading EXIF data: {input_csv}")
    rows = load_rows(input_csv)
    print(f"      {len(rows)} rows loaded")

    print(f"[3/5] Computing geotagged points, team & image summaries...")
    photos, teams_list, images = build_payload(rows, cfg)
    print(f"      geotagged points: {len(photos)} | teams: {len(teams_list)} | detail rows: {len(images)}")

    schemas = dataset_schemas(photos, images, teams_list)
    # SQL keywords / command palette (single source of truth for the UI).
    sql_keywords = [
        "SELECT", "FROM", "WHERE", "AND", "OR", "NOT", "ORDER BY", "GROUP BY",
        "LIMIT", "DISTINCT", "AS", "COUNT(*)", "COUNT", "AVG", "SUM", "MAX",
        "MIN", "LIKE", "IN", "BETWEEN", "IS NULL", "IS NOT NULL", "DESC", "ASC",
        "JOIN", "ON", "HAVING", "TOP",
    ]

    print(f"[4/5] Rendering template: {args.template}")
    with open(args.template, "r", encoding="utf-8") as f:
        html = f.read()

    html = html.replace("{{ REPORT_TITLE }}", cfg.get("report_title", "SpatialOlympics3 EXIF Report"))
    html = html.replace("{{ REPORT_SUBTITLE }}", cfg.get("report_subtitle", ""))
    html = html.replace("{{ ENGINE_LABEL }}", cfg.get("engine_label", "Offline EXIF Audit"))
    html = html.replace("{{ GENERATED_DATE }}", datetime.now().astimezone().strftime("%d %B %Y %I:%M %p %Z"))
    html = html.replace("{{ PHOTOS_JSON }}", json.dumps(photos))
    html = html.replace("{{ TEAMS_JSON }}", json.dumps(teams_list))
    html = html.replace("{{ IMAGES_JSON }}", json.dumps(images))
    html = html.replace("{{ BASEMAPS_JSON }}", json.dumps(cfg.get("basemaps", [])))
    html = html.replace("{{ TEAM_COLORS_JSON }}", json.dumps(cfg.get("team_colors", {})))
    html = html.replace("{{ DATASETS_JSON }}", json.dumps(schemas))
    html = html.replace("{{ SQL_KEYWORDS_JSON }}", json.dumps(sql_keywords))

    print(f"[5/5] Writing report: {args.output}")
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Report built. {os.path.getsize(args.output)} bytes -> {os.path.abspath(args.output)}")


if __name__ == "__main__":
    main()
