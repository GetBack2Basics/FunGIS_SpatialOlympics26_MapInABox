"""
Regression tests for the SpatialOlympics3 EXIF report pipeline.

Run from the project root (SpatialOlympics3/) — or from Working/ — with:
    pytest tests/

These tests are a SAFETY NET for the deliverable, distinct from the one-off
ad-hoc verification scripts (which are temporary). They check:
  - extract_exif produced the expected per-team CSVs + combined CSV
  - build_exif_report produced a single HTML with no leftover {{ }} tokens
  - the HTML embeds the expected datasets + the vendored AlaSQL engine
  - the bundled <script> parses as valid JS (node --check)
  - a sample SQL query runs against the vendored AlaSQL engine + baked data
"""

import os
import re
import json
import subprocess
import pytest

# ── Path resolution ────────────────────────────────────────────────
HERE = os.path.dirname(os.path.abspath(__file__))
WORKING = os.path.dirname(HERE)                      # SpatialOlympics3/Working
if not os.path.isdir(os.path.join(WORKING, "scripts")):
    WORKING = os.path.join(os.path.dirname(WORKING), "Working")  # allow run from Working/
PROJECT = os.path.dirname(WORKING)

REPORT = os.path.join(WORKING, "output", "SpatialOlympics3_EXIF_Report.html")
DATA = os.path.join(WORKING, "data")
COMBINED = os.path.join(DATA, "all_teams_exif.csv")
VENDOR_ALASQL = os.path.join(WORKING, "vendor", "alasql.min.js")
EXPECTED_TEAMS = ["The Layer Slayers", "reallybadteam", "Shit-ake", "X",
                  "Orr roads lead to success"]


def _html():
    assert os.path.exists(REPORT), f"Report missing: {REPORT}"
    with open(REPORT, "r", encoding="utf-8") as f:
        return f.read()


# ── Data / CSV layer ──────────────────────────────────────────────
def test_combined_csv_exists():
    assert os.path.exists(COMBINED), "all_teams_exif.csv not found — run extract_exif.py first"


def test_per_team_csv_exist():
    for team in EXPECTED_TEAMS:
        path = os.path.join(DATA, "exif_" + team + ".csv")
        assert os.path.exists(path), f"missing per-team CSV: {path}"


def test_combined_csv_row_count():
    # 37 files total per PROJECT_HISTORY (24 usable images + 13 zero-byte X placeholders)
    with open(COMBINED, "r", encoding="utf-8") as f:
        rows = list(__import__("csv").DictReader(f))
    assert len(rows) == 37, f"expected 37 rows, got {len(rows)}"


# ── Builder / HTML layer ──────────────────────────────────────────
def test_no_leftover_tokens():
    html = _html()
    leftovers = re.findall(r"\{\{.*?\}\}", html)
    assert not leftovers, f"leftover tokens: {leftovers[:5]}"


def test_datasets_injected():
    html = _html()
    for tok in ["const photosData =", "const teamsData =", "const imagesData =",
                "const datasets =", "const exampleSQL ="]:
        assert tok in html, f"missing injected token: {tok}"


def test_alasql_vendored_and_referenced():
    assert os.path.exists(VENDOR_ALASQL), "vendored alasql.min.js missing"
    html = _html()
    assert "../vendor/alasql.min.js" in html, "report does not reference vendored AlasQL"


def test_script_parses():
    html = _html()
    m = re.search(r"<script>(.*)</script>", html, re.S)
    assert m, "no <script> block found"
    js = m.group(1)
    proc = subprocess.run(["node", "--check", "-"], input=js,
                           capture_output=True, text=True)
    assert proc.returncode == 0, f"JS parse failed:\n{proc.stderr}"


# ── SQL engine layer (real execution via vendored AlaSQL) ──────────
_NODE_TEST = r"""
const fs = require('fs');
const alasql = require(%r);
const html = fs.readFileSync(%r, 'utf-8');
function grab(name){
  const s = html.indexOf('const '+name+' = ') + ('const '+name+' = ').length;
  let d=0,i=false,e=false,j=s;
  while(j<html.length){const c=html[j];
    if(i){if(e)e=false;else if(c==='\\')e=true;else if(c==='"')i=false;}
    else if(c==='"')i=true; else if(c==='[')d++; else if(c===']'&&d===1){d--;if(d===0)break;}
    j++;}
  return JSON.parse(html.slice(s,j+1));
}
const photos=grab('photosData'), images=grab('imagesData'), teams=grab('teamsData');
alasql('DROP TABLE IF EXISTS photos'); alasql('DROP TABLE IF EXISTS images'); alasql('DROP TABLE IF EXISTS teams');
alasql.tables.photos={data:photos.map(p=>({...p,gps_latitude:+p.gps_latitude,gps_longitude:+p.gps_longitude}))};
alasql.tables.images={data:images.map(p=>({...p,gps_latitude:p.gps_latitude?+p.gps_latitude:null,gps_longitude:p.gps_longitude?+p.gps_longitude:null}))};
alasql.tables.teams={data:teams};
const checks = [
  ['all photos', "SELECT * FROM photos ORDER BY seq;", 16],
  ['count per team', "SELECT team, COUNT(*) AS n FROM images GROUP BY team;", 3],
  ['non-geotagged', "SELECT seq, team, filename FROM images WHERE gps_latitude IS NULL OR gps_longitude IS NULL;", 8],
  ['coverage join', "SELECT t.team, COUNT(*) AS cnt FROM images i JOIN teams t ON t.team=i.team GROUP BY t.team ORDER BY cnt DESC;", 3],
];
let ok=true;
for(const [name,sql,exp] of checks){
  try{const r=alasql(sql); const n=Array.isArray(r)?r.length:(r?1:0);
    if(n!==exp){ok=false; console.log('FAIL '+name+' expected '+exp+' got '+n);}
    else console.log('PASS '+name+' -> '+n);}
  catch(err){ok=false; console.log('FAIL '+name+' -> '+err.message);}
}
console.log(ok?'SQL_OK':'SQL_FAIL');
process.exit(ok?0:1);
"""


def test_sample_sql_queries_run():
    node_test = _NODE_TEST % (VENDOR_ALASQL, REPORT)
    proc = subprocess.run(["node", "-"], input=node_test,
                          capture_output=True, text=True)
    assert proc.returncode == 0, (
        f"sample SQL queries failed:\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}"
    )


# ── End-to-end: rebuild produces valid report ─────────────────────
def test_rebuild_is_idempotent():
    """Re-running the builder on existing CSVs should succeed and keep the
    report token-free."""
    script = os.path.join(WORKING, "scripts", "build_exif_report.py")
    proc = subprocess.run(["python", script], cwd=WORKING,
                          capture_output=True, text=True)
    assert proc.returncode == 0, f"build failed:\n{proc.stderr}"
    assert not re.search(r"\{\{.*?\}\}", _html()), "tokens after rebuild"
