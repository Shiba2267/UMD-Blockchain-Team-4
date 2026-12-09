"""G03 step l: backward weeks - LIVE kworb track pages of every track whose all-time weekly peak is <= PEAK (default 10) in
Global or US (kworb *_weekly_totals pages saved by G02) and that has no live track page on disk yet. Today's live pages keep
only part of their pre-2026-03 weekly rows, but what they keep is exact (step e validates against chart pages).
Raw: data_ext/spotify/raw/kworb_track/<track_id>.html (same cache as step d; step d's parser then picks them up:
`python g03_d_trackfill.py parse`).  Usage: python g03_l_live_trackpages_peak.py [count] [PEAK]"""
import os, sys, glob, re
import pandas as pd
from g03_common import RAW, OUT, PROBE, polite_get, HostRefusing

PEAK = int([a for a in sys.argv[1:] if a.isdigit()][0]) if any(a.isdigit() for a in sys.argv[1:]) else 10
TR = os.path.join(RAW, "kworb_track")
TAG = re.compile(r"<[^>]+>")
pk = {}
for reg in ("global", "us"):
    snaps = sorted(glob.glob(os.path.join(OUT, "raw_kworb", "charts", "*", f"{reg}_weekly_totals.html")))
    raw = open(snaps[-1], "rb").read().decode("utf-8", "replace")
    for tr in re.findall(r"<tr>(.*?)</tr>", raw, re.S):
        m = re.search(r"track/([A-Za-z0-9]{22})", tr)
        if not m:
            continue
        c = [TAG.sub("", x).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        try:
            p = int(c[3])
        except ValueError:
            continue
        pk[m.group(1)] = min(pk.get(m.group(1), 999), p)
want = sorted((p, t) for t, p in pk.items() if p <= PEAK)
have = set()
for d in [os.path.join(PROBE, "tracks"), TR] + glob.glob(os.path.join(OUT, "raw_kworb", "tracks", "*")):
    have |= {os.path.basename(f)[:-5] for f in glob.glob(os.path.join(d, "*.html")) if os.path.getsize(f) > 3000}
todo = [t for p, t in want if t not in have]
# priority: tracks already seen somewhere in the assembled tables before 2025-10 (they certainly charted in the backward window)
seen = set()
for reg in ("global", "us"):
    fp = os.path.join(OUT, f"weekly_top200_{reg}.parquet")
    if os.path.exists(fp):
        F = pd.read_parquet(fp, columns=["week_end_thursday", "track_id", "alias_track_ids"])
        F = F[pd.to_datetime(F.week_end_thursday) < "2025-10-02"]
        seen |= set(F.track_id)
        for a in F.alias_track_ids.dropna():
            seen |= set(a.split(","))
todo = [t for t in todo if t in seen] + ([] if "seenonly" in sys.argv else [t for t in todo if t not in seen])
print("of which seen in the backward weeks already assembled:", sum(t in seen for t in todo), flush=True)
print(f"tracks with weekly peak <= {PEAK}: {len(want)} | live page on disk: {len(want) - len(todo)} | to fetch: {len(todo)}", flush=True)
if "count" in sys.argv:
    sys.exit()
bad = 0
for i, t in enumerate(todo):
    try:
        r = polite_get(f"https://kworb.net/spotify/track/{t}.html", ok_min_len=1000)
    except HostRefusing as e:
        print("GIVE UP on", t, e, flush=True); bad += 1
        if bad >= 5:
            raise
        continue
    if r.status_code != 200:
        print("  status", r.status_code, t, flush=True); continue
    open(os.path.join(TR, t + ".html"), "wb").write(r.content)
    if i % 50 == 0:
        print(f"  {i+1}/{len(todo)}", flush=True)
print("fetched", flush=True)
