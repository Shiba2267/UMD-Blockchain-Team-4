"""G08 step d: parse every raw file on disk that carries Spotify US daily values (no network).
  chart pages  : Wayback + live copies of kworb us_daily.html           -> interim/g08_chart_rows.parquet
  track pages  : Wayback + live copies of kworb track/<id>.html (US col) -> interim/g08_track_rows.parquet
  captures list: interim/g08_chart_captures.csv ; daily-table window of each track page: interim/g08_track_windows.parquet
Only chart dates >= 2025-11-20 are kept."""
import os, re, glob, sys
import pandas as pd
from g08_common import *

KEEP = pd.Timestamp("2025-11-20")
rel = lambda f: os.path.relpath(f, DX).replace("\\", "/")

# ---------- chart pages
files = []
for d, pat in ((os.path.join(G08, "wb_us_daily"), "*.html"), (os.path.join(DX, "probe_spotify", "wb", "us_daily"), "*.html"),
               (os.path.join(RAW, "wb", "us_daily"), "*.html"), (os.path.join(OUT, "raw_kworb", "wayback"), "us_daily_*.html"),
               (os.path.join(DX, "holiday", "raw", "wb", "us_daily"), "*.html")):
    for f in glob.glob(os.path.join(d, pat)):
        ts = re.search(r"(\d{14})\.html$", f).group(1)
        if ts >= "20251120":
            files.append((f, pd.Timestamp(ts[:8] + "T" + ts[8:], tz="UTC"), "wayback_kworb_us_daily"))
for f in (glob.glob(os.path.join(OUT, "raw_kworb", "charts", "*", "us_daily.html")) + glob.glob(os.path.join(DX, "probe_spotify", "kworb_us_daily.html"))
          + glob.glob(os.path.join(DX, "holiday", "raw", "kworb_live", "us_daily_*.html")) + glob.glob(os.path.join(G08, "kworb_live", "us_daily_*.html"))):
    files.append((f, pd.Timestamp(os.path.getmtime(f), unit="s", tz="UTC").floor("s"), "kworb_live_us_daily"))
rows, caps = [], []
for f, ts, src in sorted(files, key=lambda x: x[1]):
    cd, df = parse_us_daily(f)
    caps.append(dict(file=rel(f), capture_ts=ts, src=src, chart_date=cd, n_rows=len(df)))
    if cd is None or df.empty or cd < KEEP:
        continue
    df["chart_date"] = cd; df["capture_ts"] = ts; df["src"] = src; df["file"] = rel(f)
    rows.append(df)
C = pd.concat(rows, ignore_index=True)
caps = pd.DataFrame(caps)
caps["lag_hours_after_chart_day_start"] = (caps.capture_ts.dt.tz_localize(None) - caps.chart_date).dt.total_seconds() / 3600
caps.to_csv(os.path.join(INT, "g08_chart_captures.csv"), index=False)
C.to_parquet(os.path.join(INT, "g08_chart_rows.parquet"), index=False)
ok = caps[caps.chart_date.notna() & (caps.chart_date >= KEEP)]
print("chart files", len(caps), "| parsed in window", len(ok), "| distinct chart dates", ok.chart_date.nunique(),
      "| rows", len(C), "| n_rows != 200:", int((ok.n_rows != 200).sum()), flush=True)

# ---------- track pages
tf = []
for d in (os.path.join(G08, "wb_track"), os.path.join(RAW, "wb_track"), os.path.join(DX, "holiday", "raw", "wb_track")):
    for f in glob.glob(os.path.join(d, "*.html")):
        m = re.match(r"([A-Za-z0-9]{22})_(\d{14})\.html", os.path.basename(f))
        if m and m.group(2) >= "20251120":
            tf.append((f, m.group(1), pd.Timestamp(m.group(2)[:8] + "T" + m.group(2)[8:], tz="UTC"), "wayback_kworb_track_page"))
for pat in (os.path.join(RAW, "kworb_track", "*.html"), os.path.join(OUT, "raw_kworb", "tracks", "*", "*.html"),
            os.path.join(DX, "probe_spotify", "tracks", "*.html"), os.path.join(DX, "holiday", "raw", "kworb_track", "*.html"),
            os.path.join(DX, "probe_spotify", "kworb_track_*.html"), os.path.join(G08, "kworb_track", "*.html")):
    for f in glob.glob(pat):
        m = re.search(r"([A-Za-z0-9]{22})\.html$", f)
        if m:
            tf.append((f, m.group(1), pd.Timestamp(os.path.getmtime(f), unit="s", tz="UTC").floor("s"), "kworb_live_track_page"))
rows, wins = [], []
for i, (f, tid, ts, src) in enumerate(tf):
    try:
        title, artist, cells, win = parse_track_us_daily(f)
    except Exception as e:
        print("parse fail", f, repr(e)[:80]); continue
    if win and win[1] >= "2025-11-20":
        wins.append((tid, win[0], win[1], ts, src, rel(f)))
    for d, rk, st in cells:
        if d >= "2025-11-20":
            rows.append((tid, title, artist, d, rk, st, ts, src, rel(f)))
T = pd.DataFrame(rows, columns=["track_id", "title", "artist", "chart_date", "rank", "streams", "capture_ts", "src", "file"])
T["chart_date"] = pd.to_datetime(T.chart_date)
g = T.groupby(["track_id", "chart_date"]).streams.nunique()
print("track files", len(tf), "| US daily cells", len(T), "| distinct (track,date)", len(g), "| conflicting streams across files:", int((g > 1).sum()), flush=True)
T.to_parquet(os.path.join(INT, "g08_track_rows.parquet"), index=False)
WN = pd.DataFrame(wins, columns=["track_id", "win_start", "win_end", "capture_ts", "src", "file"])
WN["win_start"] = pd.to_datetime(WN.win_start); WN["win_end"] = pd.to_datetime(WN.win_end)
WN.to_parquet(os.path.join(INT, "g08_track_windows.parquet"), index=False)
print("track-page daily windows:", len(WN), "| median length (days)", int(((WN.win_end - WN.win_start).dt.days + 1).median()))
print(T.groupby("src").agg(files=("file", "nunique"), cells=("streams", "size"), tracks=("track_id", "nunique"), d0=("chart_date", "min"), d1=("chart_date", "max")).to_string())
