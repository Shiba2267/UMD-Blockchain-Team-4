"""G03 step d: fill chart weeks that have no direct capture (>= 2025-10-02) from kworb track pages.
Candidates for an incomplete week W: tracks on the region chart in W-3..W+3 that are not yet in W, plus tracks in the
repo daily file (read-only) during W. Each track page's weekly table gives 'pos (streams)' for Global and US.
Raw pages: data_ext/spotify/raw/kworb_track/<track_id>.html (probe / G02 caches are reused read-only if they were
fetched after the latest chart week was published).
Output: data_ext/spotify/interim/g03_track_weekly.parquet (all weekly cells, Global+US, of every crawled track page)
Usage: python g03_d_trackfill.py [count|crawl]"""
import os, sys, glob, re, time
import numpy as np, pandas as pd
from g03_common import RAW, PROBE, OUT, STRAT, polite_get, fix_mojibake

mode = sys.argv[1] if len(sys.argv) > 1 else "crawl"
INT = os.path.join(OUT, "interim")
TR = os.path.join(RAW, "kworb_track"); os.makedirs(TR, exist_ok=True)
A = pd.read_parquet(os.path.join(INT, "g03_chart_rows.parquet"))
START = pd.Timestamp("2025-10-02")
latest = A.week_end_thursday.max()
weeks = pd.date_range(START, latest, freq="W-THU")
daily = pd.read_csv(os.path.join(STRAT, "..", "YoutubeSpotify-data", "spotify_daily.csv"), usecols=["date", "track_id", "us_streams"], encoding="utf-8-sig")
daily["date"] = pd.to_datetime(daily.date)

cand = {}
prio = {}   # weeks of distance to the nearest chart appearance; adjacent-week tracks are fetched first
for reg in ("global", "us"):
    R = A[A.region == reg]
    n = R.groupby("week_end_thursday").size()
    for W in weeks:
        if n.get(W, 0) >= 200:
            continue
        have = set(R[R.week_end_thursday == W].track_id)
        near = R[(R.week_end_thursday >= W - pd.Timedelta(days=21)) & (R.week_end_thursday <= W + pd.Timedelta(days=21))]
        c = set(near.track_id) - have
        dd = daily[(daily.date > W - pd.Timedelta(days=7)) & (daily.date <= W)]
        if reg == "us":
            dd = dd[dd.us_streams.notna()]
        c |= set(dd.track_id.dropna()) - have
        # tracks already in W are also crawled when the week has no rows at all for cross-checking a sample
        dist = near.assign(d=(near.week_end_thursday - W).abs().dt.days // 7).groupby("track_id").d.min()
        for t in c:
            cand.setdefault(t, []).append(f"{reg}:{W.date()}")
            prio[t] = min(prio.get(t, 9), int(dist.get(t, 4)))
        print(reg, W.date(), "rows", int(n.get(W, 0)), "candidates", len(c))
print("distinct candidate tracks", len(cand))
if mode == "count":
    sys.exit()

latest_pub = (latest + pd.Timedelta(days=1, hours=20)).timestamp()   # chart of `latest` on kworb from ~Fri 19-20 UTC


def cached(t):
    own = os.path.join(TR, t + ".html")
    if os.path.exists(own) and os.path.getsize(own) > 3000:
        return own
    for p in [os.path.join(PROBE, "tracks", t + ".html")] + glob.glob(os.path.join(OUT, "raw_kworb", "tracks", "*", t + ".html")):
        if os.path.exists(p) and os.path.getsize(p) > 3000 and os.path.getmtime(p) > latest_pub:
            return p
    return None


todo = [t for t in sorted(cand, key=lambda t: (prio.get(t, 9), str(t))) if isinstance(t, str) and cached(t) is None]
print('todo by priority', pd.Series([prio.get(t, 9) for t in todo]).value_counts().sort_index().to_dict())
print("to fetch", len(todo), flush=True)
miss = []
for i, t in enumerate(todo):
    r = polite_get(f"https://kworb.net/spotify/track/{t}.html", ok_min_len=1000)
    if r.status_code != 200:
        miss.append(t); print("  404", t, flush=True); continue
    open(os.path.join(TR, t + ".html"), "wb").write(r.content)
    if i % 50 == 0:
        print(f"  {i+1}/{len(todo)}", flush=True)
print("fetched; 404s:", len(miss), flush=True)

CELL = re.compile(r"^\s*(\d+)\s*(?:\(\s*([\d,]+)\s*\))?\s*$")
TAG = re.compile(r"<[^>]+>")
rows = []
files = {}
for d in [os.path.join(PROBE, "tracks")] + glob.glob(os.path.join(OUT, "raw_kworb", "tracks", "*")) + [TR]:
    for f in glob.glob(os.path.join(d, "*.html")):
        files[os.path.basename(f)[:-5]] = f          # own cache wins (last)
for t, f in files.items():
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
        for h, c in zip(heads[1:], cells[1:]):
            if h not in ("Global", "US"):
                continue
            m = CELL.match(c)
            if m:
                rows.append(dict(track_id=t, title=title, artist=artist, region=h.lower(), week_end_thursday=cells[0].replace("/", "-"),
                                 rank=int(m.group(1)), streams=float(m.group(2).replace(",", "")) if m.group(2) else np.nan,
                                 page_file=os.path.relpath(f, OUT).replace("\\", "/"),
                                 capture_ts=pd.Timestamp(os.path.getmtime(f), unit="s", tz="UTC").floor("s")))
T = pd.DataFrame(rows)
T["week_end_thursday"] = pd.to_datetime(T.week_end_thursday)
T.to_parquet(os.path.join(INT, "g03_track_weekly.parquet"), index=False)
print("track pages parsed", len(files), "| weekly cells", len(T), "| tracks with cells", T.track_id.nunique(),
      "| cells without streams", int(T.streams.isna().sum()), "| non-Thursday dates", int((T.week_end_thursday.dt.dayofweek != 3).sum()))
