"""G03 step j: backward weeks (2023-01 .. 2025-09) - weekly rank + streams of top songs from ARCHIVED kworb track pages.
Today's live track pages have lost 50-70% of their weekly rows before 2026-03; Wayback copies made before that still
have them. For every track whose all-time weekly peak is <= PEAK (default 10) in Global or US (kworb *_weekly_totals
pages saved by G02) and that has a capture in the CDX list of step i, download the latest capture taken before
2026-03-01 (one per track) and parse its weekly table (Global and US columns).
Raw: data_ext/spotify/raw/wb_track/<track_id>_<timestamp>.html (captures already downloaded by G12 in
data_ext/holiday/raw/wb_track/ are parsed too, read-only).
Output: data_ext/spotify/interim/g03_track_weekly_archived.parquet
Usage: python g03_j_trackpage_archive.py [count|parse] [PEAK]"""
import os, sys, glob, re
import numpy as np, pandas as pd
from g03_common import RAW, OUT, STRAT, polite_get, fix_mojibake, HostRefusing

mode = ([a for a in sys.argv[1:] if a in ("count", "parse")] or ["crawl"])[0]
PEAK = int([a for a in sys.argv[1:] if a.isdigit()][0]) if any(a.isdigit() for a in sys.argv[1:]) else 10
INT = os.path.join(OUT, "interim")
WT = os.path.join(RAW, "wb_track"); os.makedirs(WT, exist_ok=True)
HOLT = os.path.join(STRAT, "data_ext", "holiday", "raw", "wb_track")
TAG = re.compile(r"<[^>]+>")
CELL = re.compile(r"^\s*(\d+)\s*(?:\(\s*([\d,]+)\s*\))?\s*$")


def totals(reg):
    snaps = sorted(glob.glob(os.path.join(OUT, "raw_kworb", "charts", "*", f"{reg}_weekly_totals.html")))
    raw = open(snaps[-1], "rb").read().decode("utf-8", "replace")
    rows = []
    for tr in re.findall(r"<tr>(.*?)</tr>", raw, re.S):
        m = re.search(r"track/([A-Za-z0-9]{22})", tr)
        if not m:
            continue
        c = [TAG.sub("", x).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        rows.append([m.group(1), c[0], c[3]])
    T = pd.DataFrame(rows, columns=["track_id", "name", "pk"])
    T["pk"] = pd.to_numeric(T.pk, errors="coerce")
    return T


def have_files():
    h = {}
    for d in (HOLT, WT):
        for f in glob.glob(os.path.join(d, "*.html")):
            m = re.match(r"([A-Za-z0-9]{22})_(\d{14})\.html", os.path.basename(f))
            if m and os.path.getsize(f) > 3000:
                h.setdefault(m.group(1), []).append((m.group(2), f))
    return h


if mode != "parse":
    Tg, Tu = totals("global"), totals("us")
    pk = pd.concat([Tg, Tu]).groupby("track_id").pk.min()
    want = set(pk[pk <= PEAK].index)
    cdx = pd.read_csv(os.path.join(RAW, "cdx", "cdx_trackpages_back.csv"), dtype=str)
    cdx["length"] = cdx.length.astype(int)
    cdx = cdx[(cdx.timestamp < "20260301") & (cdx.length >= 5000) & cdx.track_id.isin(want)]
    pick = cdx.sort_values("timestamp").groupby("track_id").tail(1)
    # priority: tracks already seen at rank <= 20 in a backward week first
    seen, seen_any = set(), set()
    for reg in ("global", "us"):
        fp = os.path.join(OUT, f"weekly_top200_{reg}.parquet")
        if os.path.exists(fp):
            F = pd.read_parquet(fp, columns=["week_end_thursday", "rank", "track_id", "alias_track_ids"])
            F = F[pd.to_datetime(F.week_end_thursday) < "2025-10-02"]
            seen |= set(F[F["rank"] <= 20].track_id)
            seen_any |= set(F.track_id)
            for a in F.alias_track_ids.dropna():
                seen_any |= set(a.split(","))
    if "all" not in sys.argv:
        # default: only tracks that appear somewhere in the backward weeks already assembled (2022-12 .. 2025-09); a song that
        # peaked in the top PEAK before 2023 and never charted since is of no use. 'all' lifts the restriction.
        pick = pick[pick.track_id.isin(seen_any)]
    pick = pick.assign(p=(~pick.track_id.isin(seen)).astype(int), pk=pick.track_id.map(pk)).sort_values(["p", "pk", "track_id"])
    h = have_files()
    # a capture already on disk that is at least as late as 2025-10 is good enough
    todo = [(t, ts) for t, ts in zip(pick.track_id, pick.timestamp) if not any(x[0] >= min(ts, "20251001000000") for x in h.get(t, []))]
    print(f"tracks with weekly peak <= {PEAK}: {len(want)} | with an archived capture before 2026-03: {len(pick)} | to fetch: {len(todo)}",
          "| latest-capture year:", pick.timestamp.str[:4].value_counts().sort_index().to_dict(), flush=True)
    if mode == "count":
        sys.exit()
    bad = 0
    for i, (t, ts) in enumerate(todo):
        url = f"https://web.archive.org/web/{ts}id_/https://kworb.net/spotify/track/{t}.html"
        try:
            r = polite_get(url, ok_min_len=1000)
        except HostRefusing as e:
            print("GIVE UP on", t, ts, e, flush=True); bad += 1
            if bad >= 6:
                raise
            continue
        if r.status_code != 200:
            print(t, ts, "status", r.status_code, flush=True); continue
        open(os.path.join(WT, f"{t}_{ts}.html"), "wb").write(r.content)
        if i % 25 == 0:
            print(f"  {i+1}/{len(todo)} {t} {ts} {len(r.content)}", flush=True)
    print("fetched", flush=True)

rows = []
h = have_files()
for t, lst in h.items():
    for ts, f in lst:
        raw = open(f, "rb").read().decode("utf-8", "replace")
        mt = re.search(r"Title:\s*(.*?)<br", raw, re.S); ma = re.search(r"Artist:\s*(.*?)<br", raw, re.S)
        title = fix_mojibake(TAG.sub("", mt.group(1)).strip()) if mt else None
        artist = fix_mojibake(TAG.sub("", ma.group(1)).strip()) if ma else None
        i = raw.find('<div class="weekly">')
        if i < 0:
            continue
        tab = raw[i:raw.find("</table>", i)]
        trs = re.findall(r"<tr[^>]*>(.*?)</tr>", tab, re.S)
        if not trs:
            continue
        heads = [TAG.sub("", c).strip() for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", trs[0], re.S)]
        for tr in trs[1:]:
            cells = [TAG.sub("", c).strip() for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]
            if not cells or not re.match(r"\d{4}/\d{2}/\d{2}", cells[0]):
                continue
            for hd, c in zip(heads[1:], cells[1:]):
                if hd not in ("Global", "US"):
                    continue
                m = CELL.match(c)
                if m and m.group(2):
                    rows.append(dict(track_id=t, title=title, artist=artist, region=hd.lower(), week_end_thursday=cells[0].replace("/", "-"),
                                     rank=int(m.group(1)), streams=float(m.group(2).replace(",", "")),
                                     page_file=os.path.relpath(f, os.path.join(STRAT, "data_ext")).replace("\\", "/"),
                                     capture_ts=pd.Timestamp(ts[:8] + "T" + ts[8:], tz="UTC")))
T = pd.DataFrame(rows)
T["week_end_thursday"] = pd.to_datetime(T.week_end_thursday)
T = T[T.week_end_thursday >= "2022-12-22"]
n0 = len(T)
# same track, several captures: values must agree; keep the latest capture
g = T.groupby(["track_id", "region", "week_end_thursday"]).streams.nunique()
print("archived track pages parsed:", sum(len(v) for v in h.values()), "| tracks", len(h), "| weekly cells since 2022-12-22:", n0,
      "| cells seen in >1 capture with conflicting streams:", int((g > 1).sum()))
T = T.sort_values("capture_ts").drop_duplicates(["track_id", "region", "week_end_thursday"], keep="last")
T.to_parquet(os.path.join(INT, "g03_track_weekly_archived.parquet"), index=False)
print("cells kept", len(T), "| non-Thursday dates", int((T.week_end_thursday.dt.day_of_week != 3).sum()))
