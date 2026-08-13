# SpatialOlympics3 — Runner Commands

Repeatable commands to (re)generate the EXIF CSVs and the interactive HTML
report. All commands assume you are in the `Working/` directory.

```bash
cd SpatialOlympics3/Working
```

---

## 1. One-time: install dependencies

```bash
pip install Pillow pillow-heif
# or with uv:
uv pip install Pillow pillow-heif
```

(`pillow-heif` is required to read the `.HEIC` photos from The Layer Slayers.)

---

## 2. Extract EXIF → CSVs

```bash
python scripts/extract_exif.py
```

- Walks every subfolder of `../Input` as a team.
- Reads JPEG / JPG / HEIC EXIF (camera, timestamps, GPS, dimensions, size…).
- Writes, per team: `data/exif_<team>.csv`
- Writes the combined file: `data/all_teams_exif.csv`
- Zero-byte / unreadable files produce a flagged placeholder row (kept in the
  combined CSV only).

### Options

```bash
python scripts/extract_exif.py --input  ../Input \
                               --output data \
                               --ignorecase
```

(`--ignorecase` treats `.JPG`/`.JPEG`/`.HEIC` extensions case-insensitively.)

---

## 3. Build the interactive report (HTML)

```bash
python scripts/build_exif_report.py
```

- Reads `configs/exif_report.json` (title, basemaps, team colours, input CSV).
- Reads `data/all_teams_exif.csv`.
- Injects the computed JSON into `templates/exif_report_template.html`.
- Writes `output/SpatialOlympics3_EXIF_Report.html`.

### Options

```bash
python scripts/build_exif_report.py \
    --config   configs/exif_report.json \
    --template templates/exif_report_template.html \
    --output   output/SpatialOlympics3_EXIF_Report.html
```

---

## 4. Full refresh (after new submissions)

Run both, in order:

```bash
python scripts/extract_exif.py
python scripts/build_exif_report.py
```

The HTML embeds a snapshot of the data, so **re-run both steps** whenever new
pictures land in `Input/` to keep the map, tables and SQL Explorer in sync.

---

## 5. View the report

Open the generated file in a browser:

```bash
# Windows
start output\SpatialOlympics3_EXIF_Report.html

# macOS
open output/SpatialOlympics3_EXIF_Report.html

# Linux
xdg-open output/SpatialOlympics3_EXIF_Report.html
```

The SQL Explorer runs **fully offline** (AlaSQL is vendored in
`Working/vendor/`). The **map tiles** still come from a CDN, so the map
basemaps need network access on first load (cached afterwards); the
geotagged points, tables and SQL queries all work without it.

---

## 6. Using the SQL Explorer

1. Open the report → **SQL Explorer** tab.
2. (Optional) Pick a starter from the **Example query** dropdown — it loads
   the SQL into the editor so you can modify it.
3. Build a query by double-clicking datasets/columns (left panel), clicking
   the command chips, or typing with autocomplete (tables, columns, keywords).
4. **Run Query** → results table appears below.
4. If the result has `gps_latitude`/`gps_longitude`, **Update Map from Results**
   plots those points; **Reset Map** restores the full view.
5. **Ask AI**: describe what you want in plain English, **Build Prompt**,
   **Copy Prompt**, paste into any LLM, then paste the returned SQL back into
   the editor and Run.

Example queries:

```sql
SELECT * FROM photos WHERE team = 'The Layer Slayers' ORDER BY seq;
SELECT team, COUNT(*) AS n FROM images GROUP BY team ORDER BY n DESC;
SELECT seq, team, filename, date_time_original FROM photos ORDER BY date_time_original DESC LIMIT 5;
SELECT * FROM images WHERE gps_latitude IS NULL;
```

---

## 7. Project history

Every change to this project is logged in `Working/PROJECT_HISTORY.md` (an
audit trail — newest first). Check it before assuming current behaviour.
