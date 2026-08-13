#!/usr/bin/env python3
"""
extract_exif.py
---------------
Walk the team folders under ../Input/ and emit one EXIF CSV per team into
this Working/ directory, plus a combined all_teams_exif.csv.

Designed to be repeatable: re-running picks up new images/folders and
overwrites the CSVs with fresh data.

Supports JPEG/JPG (native Pillow) and HEIC (via pillow-heif).
EXIF fields captured per image (where present):
  team, filename, file_size_bytes, file_extension, image_width,
  image_height, make, model, date_time_original, date_time,
  orientation, software, lens_model, exposure_time, f_number, iso,
  focal_length, flash, gps_latitude, gps_longitude, exif_present

Usage:
  python extract_exif.py            # uses ../Input and ./ (this dir)
  python extract_exif.py <input> <output>
"""

import os
import sys
import csv
import hashlib
import traceback

from PIL import Image, ExifTags
import pillow_heif

# Register the HEIC/HEIF opener so Pillow can open .HEIC files.
pillow_heif.register_heif_opener()

# Where this script lives is scripts/; Working is the parent, and the
# source pictures live in the Input/ folder at the project root (parent of Working).
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WORKING_DIR = os.path.dirname(SCRIPT_DIR)
PROJECT_DIR = os.path.dirname(WORKING_DIR)
DEFAULT_INPUT = os.path.join(PROJECT_DIR, "Input")
DEFAULT_OUTPUT = os.path.join(WORKING_DIR, "data")

# Ordered CSV columns.
COLUMNS = [
    "team",
    "filename",
    "file_size_bytes",
    "file_extension",
    "image_width",
    "image_height",
    "make",
    "model",
    "date_time_original",
    "date_time",
    "orientation",
    "software",
    "lens_model",
    "exposure_time",
    "f_number",
    "iso",
    "focal_length",
    "flash",
    "gps_latitude",
    "gps_longitude",
    "gps_altitude",
    "gps_direction",
    "timezone_offset",
    "file_sha256",
    "exif_present",
]

IMAGE_EXTS = {".jpg", ".jpeg", ".heic", ".png", ".tif", ".tiff", ".webp", ".dng"}


def rational_to_float(val):
    """Best-effort conversion of an EXIF value to float."""
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def gps_coords(gps):
    """Decode (latitude, longitude) in degrees from a GPS IFD dict."""
    try:
        lat = gps.get("GPSLatitude")
        lat_ref = gps.get("GPSLatitudeRef")
        lon = gps.get("GPSLongitude")
        lon_ref = gps.get("GPSLongitudeRef")
        if not lat or not lon:
            return None, None

        def to_deg(v):
            d = rational_to_float(v[0])
            m = rational_to_float(v[1])
            s = rational_to_float(v[2])
            if d is None or m is None or s is None:
                return None
            return d + m / 60.0 + s / 3600.0

        lat_val = to_deg(lat)
        lon_val = to_deg(lon)
        if lat_val is None or lon_val is None:
            return None, None
        if lat_ref == "S":
            lat_val = -lat_val
        if lon_ref == "W":
            lon_val = -lon_val
        return round(lat_val, 6), round(lon_val, 6)
    except Exception:
        return None, None


def extract_exif(path):
    """Return a dict of the CSV columns for a single image path."""
    row = {c: "" for c in COLUMNS}
    row["team"] = team_name
    row["filename"] = os.path.basename(path)
    row["file_size_bytes"] = os.path.getsize(path)
    row["file_extension"] = os.path.splitext(path)[1].lower().lstrip(".")
    row["exif_present"] = "false"

    try:
        with Image.open(path) as img:
            row["image_width"], row["image_height"] = img.size
            exif = img.getexif()
            if not exif:
                return row

            # Base IFD (keyed by tag name).
            base = {}
            for k, v in exif.items():
                base[ExifTags.TAGS.get(k, k)] = v

            # Exif sub-IFD (DateTimeOriginal, exposure, etc.).
            try:
                exif_ifd = {
                    ExifTags.TAGS.get(k, k): v
                    for k, v in exif.get_ifd(ExifTags.IFD.Exif).items()
                }
            except Exception:
                exif_ifd = {}

            # GPS sub-IFD.
            try:
                gps = {
                    ExifTags.GPSTAGS.get(k, k): v
                    for k, v in exif.get_ifd(ExifTags.IFD.GPSInfo).items()
                }
            except Exception:
                gps = {}

            def clean(v):
                """Strip null/control chars and surrounding whitespace."""
                s = str(v).replace("\x00", "")
                return "".join(c for c in s if c.isprintable() or c in " ").strip()

            row["make"] = clean(base.get("Make", ""))
            row["model"] = clean(base.get("Model", ""))
            row["orientation"] = base.get("Orientation", "")
            row["software"] = clean(base.get("Software", ""))
            row["date_time"] = clean(base.get("DateTime", ""))

            row["date_time_original"] = clean(exif_ifd.get("DateTimeOriginal", ""))
            row["lens_model"] = clean(exif_ifd.get("LensModel", ""))
            row["exposure_time"] = exif_ifd.get("ExposureTime", "")
            row["f_number"] = exif_ifd.get("FNumber", "")
            iso = exif_ifd.get("ISOSpeedRatings", exif_ifd.get("ISO", ""))
            row["iso"] = iso
            row["focal_length"] = exif_ifd.get("FocalLength", "")
            row["flash"] = exif_ifd.get("Flash", "")

            lat, lon = gps_coords(gps)
            row["gps_latitude"] = lat if lat is not None else ""
            row["gps_longitude"] = lon if lon is not None else ""

            # GPS altitude (metres; negative below sea level).
            try:
                alt = gps.get("GPSAltitude")
                if alt is not None:
                    alt_v = rational_to_float(alt)
                    if alt_v is not None:
                        row["gps_altitude"] = round(alt_v, 2)
            except Exception:
                pass
            # GPS direction/bearing (degrees, 0=North).
            try:
                d = gps.get("GPSImgDirection") or gps.get("GPSTrack")
                if d is not None:
                    dv = rational_to_float(d)
                    if dv is not None:
                        row["gps_direction"] = round(dv, 1)
            except Exception:
                pass

            # Timezone offset from the EXIF OffsetTime / OffsetTimeOriginal tags
            # (e.g. "+10:00"); falls back to OffsetTime if Original absent.
            tz = exif_ifd.get("OffsetTimeOriginal") or exif_ifd.get("OffsetTime") \
                 or base.get("OffsetTimeOriginal") or base.get("OffsetTime")
            if tz:
                row["timezone_offset"] = clean(tz)

            # File hash (content fingerprint) for duplicate detection.
            try:
                h = hashlib.sha256()
                with open(path, "rb") as fh:
                    for chunk in iter(lambda: fh.read(65536), b""):
                        h.update(chunk)
                row["file_sha256"] = h.hexdigest()
            except Exception:
                row["file_sha256"] = ""

            # A row counts as having EXIF if anything beyond size was found.
            collected = [row[c] for c in COLUMNS if c not in ("team", "filename",
                          "file_size_bytes", "file_extension", "image_width",
                          "image_height", "exif_present")]
            if any(str(v) not in ("", "None") for v in collected):
                row["exif_present"] = "true"
    except Exception as e:
        row["exif_present"] = "error"
        # Surface the error so it's visible in the data rather than lost.
        row["software"] = f"READ_ERROR: {type(e).__name__}: {e}"

    return row


def sanitize(name):
    """Make a folder/team name safe for a CSV filename."""
    clean = "".join(c if (c.isalnum() or c in " -_") else "_" for c in name)
    return clean.strip().replace(" ", "_")


if __name__ == "__main__":
    input_dir = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_INPUT
    output_dir = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_OUTPUT

    if not os.path.isdir(input_dir):
        print(f"ERROR: input dir not found: {input_dir}")
        sys.exit(1)
    os.makedirs(output_dir, exist_ok=True)

    # Gather team folders (top-level dirs under input).
    team_folders = sorted(
        d for d in os.listdir(input_dir)
        if os.path.isdir(os.path.join(input_dir, d))
    )

    all_rows = []
    summary = []

    for team_name in team_folders:
        team_path = os.path.join(input_dir, team_name)
        images = sorted(
            f for f in os.listdir(team_path)
            if os.path.isfile(os.path.join(team_path, f))
            and os.path.splitext(f)[1].lower() in IMAGE_EXTS
        )
        rows = []
        for fname in images:
            fpath = os.path.join(team_path, fname)
            rows.append(extract_exif(fpath))
        all_rows.extend(rows)
        summary.append((team_name, len(images), len(images)))

        # Per-team CSV.
        out_csv = os.path.join(output_dir, f"exif_{sanitize(team_name)}.csv")
        with open(out_csv, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        print(f"[{team_name}] {len(images)} image(s) -> {os.path.basename(out_csv)}")

    # Combined CSV.
    combined = os.path.join(output_dir, "all_teams_exif.csv")
    with open(combined, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(all_rows)
    print(f"Combined -> {os.path.basename(combined)} ({len(all_rows)} rows total)")
    print("Done.")
