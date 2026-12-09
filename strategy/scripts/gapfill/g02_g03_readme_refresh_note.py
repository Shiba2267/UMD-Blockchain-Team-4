"""Inserts / replaces the dated refresh notes of the G02 and G03 sections in data_ext/spotify/README.md (and the G03 note
in g03_m_readme_section.md, so g03_m_readme.py keeps it). Static text for the 2026-12-06/07 refresh; idempotent."""
import os, re
HERE = os.path.dirname(os.path.abspath(__file__))
RD = os.path.normpath(os.path.join(HERE, "..", "..", "data_ext", "spotify", "README.md"))

G02 = """<!-- G02-REFRESH:BEGIN -->
**Refresh 2026-12-07 03:43 UTC** (`logs/G02_run6_20261206.log` interrupted after 343 pages, `logs/G02_run7_20261206.log` completed it; full run of `G02_kworb_recent_daily.py`). The numbers of this note supersede the 2026-12-01 figures below.
- kworb chart date at fetch: 2026-12-04 (page Last-Modified Sat 05 Dec 2026 22:11 GMT; 2026-12-05 was still not on kworb at 03:48 UTC on 12-07). Weekly pages: week ending 2026-12-03.
- Parquet now 14,254 rows, 528 track ids, 2026-10-30 .. 2026-12-04 = 36 days in both regions (7,164 Global + 7,090 US), all `kworb_track_page`; 58 alias rows collapsed; 6 `suspect_...` rows (unchanged).
- Global: ranks 1-10 complete 36/36 days, 1-50 36/36, 1-100 contiguous 33/36, 1-200 complete 22/36, median / min contiguous depth 200 / 64. US (not used, out of scope): 36/36, 35/36, 29/36, 10/36, 181.5 / 20.
- 11,849 cells seen in two or more raw files: 0 conflicting streams, 0 conflicting ranks. Overlap with `spotify_daily.csv` unchanged (1,616/1,616 and 1,420/1,420 Global).
- Fri..Thu sum of dailies vs the live weekly chart, week ending 2026-12-03: Global 150/153 exact, 152/153 within 0.1%, max relative diff 0.0097 (Rockin' Around The Christmas Tree, see the G04 section); weekly top 10: 10/10 with 7 dailies, top 50: 50/50. US 159/162 exact, max 0.00085.
- Raw: `raw_kworb/charts/20261207T025842Z/` (8 pages), `raw_kworb/tracks/2026-12-04/` (732 track pages), 3 new Wayback daily-page copies; `manifest.csv` now 1,524 fetches, all HTTP 200.
- The days 2026-10-30 .. 2026-11-03 are no longer on the live track pages; they are kept from the 2026-11-29 snapshot on disk.
<!-- G02-REFRESH:END -->
"""

G03 = """<!-- G03-REFRESH:BEGIN -->
**Refresh 2026-12-07 UTC** (live kworb weekly pages fetched 2026-12-07 02:58 UTC; `g03_c_parse.py`, `g03_d_trackfill.py` (0 new pages needed), `g03_e_build.py`; logs `logs/g03_*_20261206.log`). No new Wayback CDX pull. The numbers of this note supersede the 2026-12-01 figures below.
- Latest published chart week: week ending Thursday 2026-12-03, `direct_capture_200` in both regions (200 rows, live page).
- `weekly_top200_global.parquet` 37,663 rows, 208 weeks (2022-12-15 .. 2026-12-03); `weekly_top200_us.parquet` 37,663 rows, 207 weeks. `history/spotify_weekly_2023_2025.parquet` 49,963 rows.
- Target window 2025-10-02 .. 2026-12-03 = 62 weeks per region: all 200 ranks exact 62/62 (Global 60 direct + 2 rebuilt; US 59 + 3); #1-#10 exact 62/62.
- Holdout weeks (`is_holdout_week`): 2026-11-19, 2026-11-26, 2026-12-03.
- Polymarket check unchanged and still non-holdout only: 122 of 122 named winners agree. 0 conflicts between captures; derived-vs-direct 32,812 / 32,812 cells equal.
<!-- G03-REFRESH:END -->
"""


def put(s, tag, block, header_rx):
    rx = re.compile(r"<!-- %s:BEGIN -->.*?<!-- %s:END -->\n" % (tag, tag), re.S)
    if rx.search(s):
        return rx.sub(lambda m: block, s)
    m = re.search(header_rx, s, re.M)
    if not m:
        raise SystemExit("header not found for " + tag)
    i = s.index("\n", m.end()) + 1
    return s[:i] + "\n" + block + s[i:]


s = open(RD, encoding="utf-8").read()
s = put(s, "G02-REFRESH", G02, r"^## G02 - .*$")
s = put(s, "G03-REFRESH", G03, r"^## G03 \(\+ Spotify part of G13\).*$")
open(RD, "w", encoding="utf-8").write(s)
sp = os.path.join(HERE, "g03_m_readme_section.md")
t = open(sp, encoding="utf-8").read()
t = put(t, "G03-REFRESH", G03, r"^## G03 \(\+ Spotify part of G13\).*$")
open(sp, "w", encoding="utf-8").write(t)
print("sections:", re.findall(r"^## .*$", s, flags=re.M), "| README chars", len(s))
