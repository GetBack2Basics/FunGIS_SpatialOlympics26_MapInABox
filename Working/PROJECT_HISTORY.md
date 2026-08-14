# SpatialOlympics3 — Project History

Working notes and an audit trail of actions taken on the SpatialOlympics3
photo/EXIF extraction project.

## Goal
Review the team-submitted pictures under `Input/`, build a per-team CSV of
their EXIF metadata (camera, timestamps, GPS, dimensions, etc.) using a
repeatable Python script, and keep a running history of the project.

## Directory layout
```
SpatialOlympics3/
├── Input/                    # Raw team picture folders (source of truth)
│   ├── Orr roads lead to success/   (empty — 0 images)
│   ├── reallybadteam/               (6 × JPEG)
│   ├── Shit-ake/                    (2 × JPG, OPPO phone)
│   ├── The Layer Slayers/           (16 × HEIC, iPhone 14)
│   └── X/                           (13 × 0-byte JPG — empty placeholders)
└── Working/                   # Created for this work
    ├── extract_exif.py              (repeatable extractor)
    ├── PROJECT_HISTORY.md           (this file)
    ├── all_teams_exif.csv           (combined)
    └── exif_<team>.csv              (one per team)
```

## Actions taken (newest first)

### 2026-08-14 (14) — Add `serve_report.py` to bypass the `file://` console notice
The report still logged a benign Edge "unsafe attempt to load …Report.html
from frame …Report.html — 'file:' URLs are treated as unique security origins"
notice when opened via `file://` (double-click). Vendoring Leaflet + dropping
fonts already removed the 12 "Tracking Prevention blocked access to storage"
warnings; this one is a `file://` origin quirk, not a page bug (proven: 0
console errors when served over http://, and the built file contains no
iframe/object/window.open/self-navigation).

- Added `Working/serve_report.py` — a one-command static server
  (`http://127.0.0.1:8137/output/SpatialOlympics3_EXIF_Report.html`) that
  auto-opens the browser and sends `Cache-Control: no-store`. Verified it
  serves the report (HTTP 200).
- Documented the cause + the launcher in README "Opening the report"
  section. Open-via-http gives a fully clean console; only map tiles need net.

### 2026-08-14 (13) — Vendor Leaflet + drop font CDN (kill Tracking Prevention warnings)
User reported Edge console spam on open: "Tracking Prevention blocked access to
storage" ×12 + an "unsafe attempt to load …Report.html" self-load error.

- **Root cause:** the report pulled Google Fonts + Leaflet from CDNs on load;
  on a `file://` page Edge's Tracking Prevention blocks storage for those
  cross-origin origins, which cascaded into the self-load error. The report
  itself rendered fine — these were security warnings, not a fault.
- **Fix — make the page self-contained at load:**
  - Vendored **Leaflet 1.9.4** locally → `Working/vendor/leaflet/`
    (`leaflet.js`, `leaflet.css`, `images/*.png`). `node --check` on the JS.
  - Template `<head>` now loads `../vendor/leaflet/leaflet.{js,css}` instead of
    unpkg; removed the three Google Fonts `<link>`/preconnect tags.
  - Replaced `'Outfit'` → system-ui stack and `'JetBrains Mono'` → ui-monospace
    stack across all CSS (the page now looks right with zero network at load).
  - The **only** remaining external URLs are map **tile** servers
    (OSM/CARTO/ArcGIS/QLD) — plain image tiles, not classified as trackers, so
    Tracking Prevention won't block them. The map needs network for tiles by
    design; everything else (EXIF, SQL Explorer, panels) is fully offline.
- **Verification:** rebuilt; remaining https URLs = tile servers only (no
  fonts/leaflet-CDN); `node --check` passes; pytest 9/9 green.

### 2026-08-14 (12) — Draggable/resizable panel layout + minimized movable legend
User: elements must move & resize; show map first then tabs; legend minimized
by default and movable.

- **Template (`templates/exif_report_template.html`):** replaced the fixed
  two-column `grid-dashboard` + single tabbed card with **three stacked,
  draggable + resizable `.panel`s**, in the requested order:
  1. **Map panel** (Geotagged Submissions Map + source toggles + time-slider),
  2. **Data panel** (tabs: Data List / SQL Explorer),
  3. **Team Submission Summary** panel (scorecard + compliance callouts).
- Each panel has a drag handle (`.panel-head`, with a ⠿ grip) and a
  bottom-right resize handle (`.panel-resizer`, min 320×240). Dragging moves
  the panel within the container; resizing grows it and re-sizes the map
  (`map.invalidateSize()`). Panels start at fixed heights (620/640/540 px).
- **Legend** rewritten from a fixed `L.control` into a **minimized-by-default
  movable element**: only a `🗺 Legend ▸` pill shows initially (`.hidden` in
  markup); clicking toggles the panel open; it can be dragged by its title
  bar anywhere over the map panel (clamped to bounds, pointer + touch
  supported); a ✕ closes it. Team swatches are injected into `#legend-list`.
- CSS: `.panel` / `.panel-head` / `.panel-resizer` / `.legend-toggle` /
  `.legend-panel` added; map panel body is a flex column so `#map` fills the
  space left by the toggles + slider (no forced scrollbar).
- **Verification:** rebuilt (1.25 MB); no leftover `{{ }}`; `node --check`
  passes; ad-hoc checks confirm map-panel-first ordering, 3 resizers, legend
  starts `.hidden`, drag/resize JS present, scorecard/callout intact; full
  pytest suite 9/9 green.

### 2026-08-14 (11) — Richer EXIN extraction + per-team data-quality scorecard + compliance callouts
User picked the three "high value" items from the improvement list.

**Richer EXIF (`scripts/extract_exif.py`):**
- Added `hashlib`; new CSV columns: `gps_altitude`, `gps_direction`,
  `timezone_offset`, `file_sha256`. GPS altitude/direction decoded from the
  GPS IFD; timezone from EXIF `OffsetTime`/`OffsetTimeOriginal`; SHA-256
  content hash of each file (for duplicate detection). Re-ran → 49 image rows
  (Orr now has 12 readable images), with altitude/direction/tz/hash populated
  where present.

**Scorecard (`scripts/build_exif_report.py`):**
- `build_payload()` now returns a 4th value: `cross_team_dups` (files whose
  content hash appears in >1 team). Per-team summary gained `geotag_coverage_pct`,
  `datetime_pct`, `camera_count`, `camera_consistent`, `duplicate_count`, plus
  a `status` of OK / Review / No GPS / Empty and a human-readable `flag`.
- `dataset_schemas` hides `thumbnail` + `file_sha256` (blobs) but now exposes
  the richer QA columns (gps_altitude, gps_direction, iso, exposure_time, …).
- Injected `{{ CROSS_TEAM_DUPS_JSON }}`.

**Template (`templates/exif_report_template.html`):**
- Team Summary table gained Geo %, Datetime %, Cameras (with "mixed" tag),
  Dups columns.
- A **compliance callout** block above the table: warns on teams that
  submitted photos but geotagged NONE, and on cross-team duplicate files; or
  shows an all-clear when none.
- Per-image Data List table gained Alt / ISO / Exp·f columns; rows carry the
  full richer-EXIF record.
- `.callout` / `.warn` / `.ok` styles added.

**Verification:** rebuilt (1.24 MB); no leftover `{{ }}`; `node --check`
passes; Node sim of scorecard math confirmed — Layer Slayers 100%/OK, Orr
41.7%/Review, 3 no-GPS teams (Shit-ake, X, reallybadteam) flagged, 0 cross-team
dups.

### 2026-08-14 (10) — Example-query dropdown in SQL Explorer
User: add a couple of queries into a dropdown people can choose and modify.

- **Template (`templates/exif_report_template.html`):**
  - Added an "Example query" `<select>` above the editor, populated with 8
    ready-made queries (all photos / by team / counts per team / 5 most
    recent / non-geotagged / geotagged-coverage JOIN / distinct cameras /
    GPS bounding box).
  - Selecting one **loads the SQL into the editor** (editable) and focuses it
    — it does NOT auto-run, so users can tweak then press Run.
  - Added `.example-select` style.
- **Verification:** rebuilt; `node --check` passes; ran all 8 example queries
  against the vendored AlaSQL + baked-in data — 7 passed first try, the
  coverage `JOIN` initially failed because AlaSQL rejected the alias `total`
  (reserved-word collision) → renamed to `cnt`, now passes (Slayers 100%,
  Shit-ake 0%, reallybadteam 0%).

### 2026-08-14 (9) — Vendor AlaSQL locally (fix SQL engine load failure)
User hit `SQL engine (AlaSQL) failed to load` — the CDN `<script>` was
blocked/offline. Fixed by vendoring the library so the SQL Explorer works
fully offline.

- Downloaded AlaSQL **v4.17.2** (jsdelivr) → `Working/vendor/alasql.min.js`
  (511 KB; `node --check` passes).
- Template `<head>` now loads `../vendor/alasql.min.js` instead of the CDN
  URL. `../` resolves to `Working/vendor/` from both `templates/` (preview)
  and `output/` (built report), so the single file serves both.
- **Verified by running real queries in Node** against the vendored engine +
  the baked-in data: `WHERE team=…` (16 rows), `GROUP BY team` counts,
  `ORDER BY date_time_original DESC LIMIT 3`, and `gps_latitude IS NULL` (8
  rows) all return correct results.
- Note: the Leaflet map/tiles still come from CDN (unchanged behaviour).

### 2026-08-14 (8) — Project READMEs
Added two docs at the project root:
- `README.md` — overview, layout tree, how the Spatial_Report_Crafter
  token-injection pattern works, dependencies, data caveats, repeatability.
- `README_runner.md` — full command reference: install deps, run
  `extract_exif.py`, run `build_exif_report.py` (with options), full refresh,
  how to open the report, SQL Explorer usage + example queries.

### 2026-08-14 (7) — "Ask AI" SQL prompt builder
User: add a component to ask an LLM (in plain English) to generate the SQL,
returning copy-paste-ready text for the user to paste into an external LLM and
paste the SQL reply back. No direct API call (keeps it offline / no keys).

- **Template (`templates/exif_report_template.html`):** new "Ask AI" box in
  the SQL Explorer pane.
  - Free-text question input + **Build Prompt** button that composes a
    self-contained prompt: includes the exact table/column schema (from the
    injected `DATASETS_JSON`), rules (single quotes, no markdown fences,
    only the SQL), and the user's request. **Copy Prompt** button copies it
    to the clipboard. User pastes the LLM's SQL reply into the editor and
    presses Run.
- **Verification:** rebuilt; JS `node --check` passes; schema injection
  confirmed (photos/images/teams columns present).

### 2026-08-14 (6) — SQL Explorer tab
User: a tab beside "Data List" to build/run SQL over the datasets, with a
clickable/draggable command palette, autocomplete of datasets/columns/keywords,
and map updates from query results.

- **Builder (`build_exif_report.py`):**
  - Added `dataset_schemas(photos, images, teams)` → emits each table's
    column list; injected as `{{ DATASETS_JSON }}` along with
    `{{ SQL_KEYWORDS_JSON }}` (command palette list, single source of truth).
- **Template (`templates/exif_report_template.html`):**
  - Added AlaSQL (CDN) — in-browser SQL over the injected arrays (consistent
    with existing Leaflet CDN use; offline once cached).
  - Per-Image card is now **tabbed**: `Data List` (existing table) +
    `SQL Explorer`.
  - SQL Explorer has: (a) a **dataset/column tree** (double-click inserts;
    columns draggable), (b) a **command palette** of SQL keywords/operators
    (click or drag to insert), (c) an **editor** with live **autocomplete**
    (datasets + columns + keywords, arrow/Tab/Enter/Esc), (d) **Run Query** →
    results table + row count + error box, (e) **Update Map from Results**
    (plots query rows that have `gps_latitude/gps_longitude` via the reused
    `makePhotoMarker` factory) + **Reset Map**.
  - Refactored marker creation into `makePhotoMarker(p)` so default view and
    query results share identical popups/numbering.
- **Verification:** rebuilt; no leftover `{{ }}`; 16 thumbnails still embedded;
  `node --check` passes; dataset schema columns correct.

### 2026-08-14 (5) — Numbered map markers + photo-in-popup
User: markers should show the capture-order number, and clicking a marker
should show the actual picture + metadata.

- **Builder (`build_exif_report.py`):**
  - Added `pillow_heif.register_heif_opener()` (HEIC is the Layer Slayers
    team; without it the thumbnail read failed silently → empty popups).
  - Added `make_thumbnail(team, filename, input_root)`: opens the source
    image from `Input/<team>/`, downsizes to 320px, JPEG q70, returns a
    `data:image/jpeg;base64,…` URI. Attached as `thumbnail` on each photo.
  - `input_root` resolved from config `source_dir` (`../Input` → project root).
- **Template (`exif_report_template.html`):**
  - Markers changed from `circleMarker` to `L.marker` + `L.divIcon` showing
    the **`#seq` number** in a team-coloured circle (`.seq-marker` strips the
    default divIcon box).
  - Popup now leads with the **thumbnail `<img>`** (falls back to "image not
    available") followed by file / camera / captured / lat-lon metadata.
- **Verification:** report regenerated; 16 base64 thumbnails embedded (file
  ~29 KB → ~366 KB); `node --check` passes; no leftover `{{ }}`.

### 2026-08-14 (4) — Restructure Working/ into standard layout
Reorganised `Working/` so scripts, derived data, and output live in their own
folders (mirrors the repo's `scripts/ configs/ templates/` convention):

```
SpatialOlympics3/
├── Input/                      # source team pictures (unchanged)
└── Working/
    ├── scripts/                # extract_exif.py, build_exif_report.py
    ├── configs/                # exif_report.json
    ├── templates/              # exif_report_template.html
    ├── data/                   # derived CSVs (exif_<team>.csv, all_teams_exif.csv)
    ├── output/                 # SpatialOlympics3_EXIF_Report.html
    └── PROJECT_HISTORY.md
```

- Moved `extract_exif.py` → `scripts/`, CSVs → `data/`, report HTML → `output/`.
- `extract_exif.py`: output default now `../data`; input still `../Input`
  (project root, parent of Working/).
- `build_exif_report.py`: output default now `../output`; reads `input_csv`
  from config resolved against `Working/` (was wrongly joining against
  `configs/`). Config `input_csv` updated to `data/all_teams_exif.csv`.
- Re-ran both scripts; verified report regenerates correctly (JSON valid,
  `node --check` passes).
- **Run from anywhere:** `python scripts/extract_exif.py` then
  `python scripts/build_exif_report.py`.

### 2026-08-14 (3) — Add source toggles + datetime sequence numbers
User requested: (a) toggle each team "source" on/off on the map, and
(b) a global `#` ordering number for images by capture datetime.

- **Builder (`scripts/build_exif_report.py`):**
  - Added `parse_dt()` to parse EXIF `YYYY:MM:DD HH:MM:SS` timestamps.
  - Reworked `build_payload()`: build per-image records first, sort by
    `(datetime or max, team, filename)`, then assign `seq` = 1..N. Photos and
    the detail table both carry `seq`; detail table is emitted already in
    datetime order.
- **Template (`templates/exif_report_template.html`):**
  - New `#` column in the per-image detail table (monospace, bold).
  - Marker popups now show `#<seq> — <team>`.
  - Map markers grouped into **per-team `L.layerGroup`s** instead of one
    flat layer. A **source-toggle chip row** (`#source-toggles`) lists every
    team (colour swatch + checkbox); ticking adds/removes that team's layer.
    Teams with geotagged photos default ON; the Leaflet `L.control.layers`
    overlay panel is also keyed per team. Toggles + layer control stay in sync.
- **Verification:** seq numbers contiguous (1–24) in datetime order (Layer
  Slayers #1–#16 in capture order); JS passes `node --check`.
- Output regenerated: `Working/SpatialOlympics3_EXIF_Report.html`.

### 2026-08-14 (2) — Map & report via Spatial_Report_Crafter process
Mapped the EXIF data and generated an interactive report, following the
process in [GetBack2Basics/Spatial_Report_Crafter](https://github.com/GetBack2Basics/Spatial_Report_Crafter).

- **Process adopted:** the repo's *config-driven Leaflet HTML report* pattern
  (`config JSON` + `HTML template with {{PLACEHOLDER}} tokens` + `python builder
  that injects json.dumps() via token replacement`). No Wherobots/cloud backend
  was needed — the local EXIF CSVs are the "spatial backend".
- **Repo study:** fetched README, `scripts/build_config_report.py`,
  `configs/national_suitability.json`, and the Leaflet template to mirror the
  structure, styling (dark glass dashboard), and `{{TOKEN}}` → `json.dumps`
  injection convention.
- **Created** under `Working/` (mirroring the repo layout):
  - `configs/exif_report.json` — report title/subtitle, input CSV path,
    `team_colors`, and `basemaps` (OSM, Light, Esri Satellite, QLD Topo).
  - `templates/exif_report_template.html` — Leaflet dark dashboard with
    `{{ REPORT_TITLE }}`, `{{ PHOTOS_JSON }}`, `{{ TEAMS_JSON }}`,
    `{{ IMAGES_JSON }}`, `{{ BASEMAPS_JSON }}`, `{{ TEAM_COLORS_JSON }}`,
    geotagged map, team summary table, per-image data-quality table.
  - `scripts/build_exif_report.py` — reads `all_teams_exif.csv`, computes
    geotagged points / per-team + per-image summaries + flags, injects JSON,
    writes the HTML. Repeatable; supports `--config/--template/--output`.
- **Findings surfaced in the report:**
  - Only **The Layer Slayers** (16 × iPhone 14 HEIC) carry GPS — all clustered
    around Atherton, QLD (≈ -16.92, 145.78). Mapped with team-colour markers.
  - `Shit-ake` (OPPO Reno13 5G, timestamped) and `reallybadteam` (minimal EXIF)
    have **no GPS** → flagged "No GPS".
  - `X/` (13 × 0-byte) and `Orr roads lead to success/` (empty) → flagged.
- **Verification:** all 5 injected JSON blocks parse cleanly (16 points, 4
  teams, 24 detail rows, 4 basemaps, 5 team colours); JS passes `node --check`.
- **Output:** `Working/SpatialOlympics3_EXIF_Report.html` (self-contained
  interactive report; open in a browser).

### 2026-08-14 (1) — Initial EXIF extraction build
- **Created** `Working/` directory for all working outputs.
- **Inspected** `Input/`: 5 team folders. Found mixed formats: JPEG (`reallybadteam`,
  `Shit-ake`), HEIC (`The Layer Slayers`), and 13 zero-byte JPG placeholders (`X/`).
  `Orr roads lead to success/` is empty.
- **Environment check:** Python 3.11.15, Pillow 12.2.0 present. No HEIC support in
  Pillow by default; no `exifread`/`pyexiv2`.
- **Installed** `pillow-heif` (1.5.0) so `.HEIC` EXIF can be read via Pillow.
- **Wrote** `extract_exif.py`:
  - Walks each top-level folder under `Input/` as a "team".
  - Reads JPEG/HEIC EXIF via Pillow + `pillow_heif.register_heif_opener()`.
  - Captures: team, filename, size, ext, width/height, make, model,
    DateTimeOriginal, DateTime, orientation, software, lens, exposure, f-number,
    ISO, focal length, flash, decoded GPS lat/lon, and an `exif_present` flag.
  - Strips null/control bytes from camera make/model strings (OPPO/Reno13 issue).
  - Emits one `exif_<team>.csv` per team plus `all_teams_exif.csv`.
  - Repeatable: re-running regenerates all CSVs; CLI args allow custom
    input/output paths.
- **Ran** the script. Results:
  | Team | Images | EXIF |
  |------|-------:|------|
  | Orr roads lead to success | 0 | empty CSV |
  | reallybadteam | 6 | JPEG, mostly 180×320, no make/model, only orientation |
  | Shit-ake | 2 | OPPO Reno13 5G, dated 2026-08-13 17:14, 3072×4096 |
  | The Layer Slayers | 16 | iPhone 14 HEIC, dated 2026-08-13 15:54, with GPS (Atherton, QLD ≈ -16.92, 145.78) |
  | X | 13 | 0-byte files → `error` rows (cannot identify image) |
  | **Total** | **37** | |

## Observations / data-quality notes
- `X/` images are 0 bytes — they are empty placeholders, not readable images.
  Flagged `exif_present = error` for traceability rather than silently dropped.
- `reallybadteam` JPEGs carry minimal EXIF (no camera make/model, only
  orientation) — likely screenshots or stripped images.
- `The Layer Slayers` HEIC files have full EXIF incl. GPS; `clean`ing null bytes
  was required for OPPO strings but also applied uniformly.
- `Orr roads lead to success/` has no images yet — empty CSV produced; re-run
  when they submit.

## How to repeat / extend
```bash
# from Working/
python extract_exif.py                 # uses ../Input -> Working/
python extract_exif.py <input> <out>  # custom paths

# build the interactive map/report (Spatial_Report_Crafter pattern)
python scripts/build_exif_report.py
python scripts/build_exif_report.py --config configs/exif_report.json \
    --template templates/exif_report_template.html \
    --output SpatialOlympics3_EXIF_Report.html
```
Add a new team folder under `Input/` and re-run both scripts; its
`exif_<team>.csv` and report entry appear automatically. New image extensions
can be added to `IMAGE_EXTS` in `extract_exif.py`. To add a new team colour or
basemap, edit `configs/exif_report.json`.
