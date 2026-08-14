# SpatialOlympics3 — Team Photo EXIF Audit

A self-contained, repeatable pipeline that turns the team-submitted pictures
for the *SpatialOlympics3* mapping competition into per-team EXIF metadata
CSV files and an interactive HTML audit/report.

## What it does

1. **Extracts EXIF** from every image under `Input/<team>/` (JPEG, JPG, HEIC)
   — camera make/model, capture timestamp, GPS coordinates (incl. **altitude
   and bearing**), timezone, exposure/f-number/ISO, file dimensions, and a
   **SHA-256 content hash** (for duplicate detection) — and writes one CSV
   per team plus a combined `all_teams_exif.csv`.
2. **Builds an interactive report** (`output/SpatialOlympics3_EXIF_Report.html`)
   with:
   - a **map** of geotagged submissions (team-coloured, numbered in capture
     order, with the actual photo + metadata in each popup), plus a
     **capture-order time-slider** (▶ Play to animate the photos appearing),
   - per-team **source toggles**,
   - a **Team Submission Summary** scorecard — geotag coverage %, timestamp
     coverage %, camera consistency, duplicate-file count, and a **compliance
     callout** flagging teams that submitted photos but geotagged NONE and any
     cross-team duplicate files,
   - a **Data List** table of every usable image (with capture-order `#`,
     thumbnail, richer-EXIF columns, and data-quality flags), plus a
     search/filter box, and
   - a **SQL Explorer** tab where you can query the datasets in-browser
     (AlaSQL), with a clickable/draggable command palette, autocomplete over
     the real dataset schemas, result tables, an **Export Results CSV** button,
     example-query dropdown, and a button to **plot query results back onto the
     map**. An **"Ask AI"** box builds a copy-paste prompt you can hand to any
     LLM to generate the SQL for you.

## Layout

```
SpatialOlympics3/
├── Input/                      # source team pictures, one folder per team
│   ├── The Layer Slayers/      #   (.HEIC, iPhone — all geotagged)
│   ├── reallybadteam/
│   ├── Shit-ake/
│   └── X/                      #   zero-byte placeholders (scanned docs)
└── Working/
    ├── scripts/
    │   ├── extract_exif.py      # step 1: pictures -> per-team CSVs
    │   └── build_exif_report.py # step 2: CSVs -> HTML report
    ├── configs/
    │   └── exif_report.json     # report title, basemaps, team colours, input CSV
    ├── templates/
    │   └── exif_report_template.html  # Leaflet dashboard ({{TOKEN}} injection)
    ├── data/                    # derived CSVs (exif_<team>.csv, all_teams_exif.csv)
    ├── output/                  # SpatialOlympics3_EXIF_Report.html
    ├── PROJECT_HISTORY.md       # running audit trail of every change
    ├── README.md
    └── README_runner.md
```

## How it works (the "Spatial_Report_Crafter" pattern)

The report follows the same convention as
[Spatial_Report_Crafter](https://github.com/GetBack2Basics/Spatial_Report_Crafter):

```
config JSON  →  HTML template with {{PLACEHOLDER}} tokens  →  python builder
                reads data, injects it as JSON via token replacement, writes HTML
```

No external spatial backend is needed — the "database" is the local EXIF CSVs.
The browser runs everything offline (Leaflet for the map, AlaSQL for the SQL
Explorer; both are cached from CDN after first load).

## Dependencies

- Python 3.10+
- `Pillow` (image/EXIF reading)
- `pillow-heif` (HEIC/HEIF support — required for the Layer Slayers team)
- **AlaSQL** and **Leaflet** are both **vendored** locally (under
  `Working/vendor/`) — no download needed at runtime. The map still fetches
  **basemap tiles** from public tile servers (OSM / CARTO / ArcGIS / QLD),
  so the map view needs network; everything else (EXIF tables, the SQL
  Explorer, scorecard, draggable panels) works fully offline.
- Fonts fall back to the **system UI stack** (no external font fetch), so the
  page makes no third-party requests at load.

```bash
pip install Pillow pillow-heif
# or, if you use uv:
uv pip install Pillow pillow-heif
```

## Data caveats

- Only **The Layer Slayers** currently have GPS, so they are the only markers
  with map points. Other teams' source toggles still appear but plot nothing
  until geotagged photos are submitted.
- `X/` contains zero-byte placeholder files (scanned docs); they produce empty
  CSV rows flagged `error` and are excluded from the interactive tables by
  design (kept in `all_teams_exif.csv` for completeness).
- The SQL Explorer queries a **snapshot** of the data baked into the HTML at
  build time. Re-run the builder after adding new submissions (see
  `README_runner.md`).

## Repeatability

Every step is scripted. To refresh everything after new picture submissions:

```bash
cd SpatialOlympics3/Working
python scripts/extract_exif.py
python scripts/build_exif_report.py
```

See `README_runner.md` for the full command reference.

## Opening the report (avoid the `file://` console warning)

Opening `output/SpatialOlympics3_EXIF_Report.html` by **double-clicking** it
loads it from a `file://` URL. Edge/Chrome then treat the page as a unique
security origin and log a benign message:

> Unsafe attempt to load URL file:///…/Report.html from frame with URL
> file:///…/Report.html. 'file:' URLs are treated as unique security origins.

The report **renders and works fine** — this is only a console notice, not a
bug. Vendored Leaflet + local fonts mean the page makes no third-party
requests at load, so the earlier "Tracking Prevention blocked access to
storage" warnings are gone. To get a completely clean console, **serve the
report over http://** instead of opening the file directly:

```bash
cd SpatialOlympics3/Working
python serve_report.py          # opens http://127.0.0.1:8137/output/...Report.html
```

Only the map **basemap tiles** need internet (OSM / CARTO / ArcGIS / QLD); the
EXIF tables, SQL Explorer, scorecard and draggable panels are fully local.
