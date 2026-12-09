"""G03 step c: parse every kworb weekly chart capture on disk (probe Wayback, new Wayback, live) and build
 - data_ext/spotify/interim/g03_captures.csv       one row per capture file (week shown, rows, capture_ts)
 - data_ext/spotify/interim/g03_chart_rows.parquet  per region/week: direct rows (best capture) + rows derived
   from the following week's page (streams - Streams+, rank + P+).
No network. Also prints consistency checks (derived vs direct)."""
import os, glob, re
import numpy as np, pandas as pd
from g03_common import RAW, PROBE, OUT, REGIONS, parse_weekly

INT = os.path.join(OUT, "interim"); os.makedirs(INT, exist_ok=True)


def capture_files(page):
    fs = []
    for d, src in ((os.path.join(PROBE, "wb", page), "wayback"), (os.path.join(RAW, "wb", page), "wayback")):
        for f in sorted(glob.glob(os.path.join(d, "*.html"))):
            fs.append((f, src, os.path.basename(f)[:14]))
    for f in sorted(glob.glob(os.path.join(RAW, "kworb_live", page + "_*.html"))):
        fs.append((f, "kworb_live", re.search(r"_(\d{14})\.html", f).group(1)))
    return fs


def pplus(txt):
    t = (txt or "").strip()
    if t == "=":
        return 0
    if re.fullmatch(r"[+-]\d+", t):
        return int(t)
    return None


caps, direct, derived = [], [], []
for reg, page in REGIONS.items():
    for f, src, ts in capture_files(page):
        meta, df = parse_weekly(f)
        cts = pd.Timestamp(ts[:8] + "T" + ts[8:], tz="UTC")
        caps.append(dict(region=reg, file=os.path.relpath(f, OUT).replace("\\", "/"), source=src, capture_ts=cts,
                         week_end_thursday=meta["week"], n_rows=meta["n"]))
        if meta["n"] == 0 or meta["week"] is None:
            continue
        wk = pd.Timestamp(meta["week"])
        df = df.copy()
        df["region"] = reg; df["week_end_thursday"] = wk; df["source"] = "kworb_weekly_page_" + src
        df["capture_ts"] = cts; df["quality"] = "direct"
        direct.append(df)
        dd = df[df.streams_change.notna()].copy()
        dd["pp"] = dd.rank_change_txt.map(pplus)
        dd["streams"] = dd.streams - dd.streams_change
        dd["total_streams"] = dd.total_streams - (dd.streams + dd.streams_change)
        dd["rank"] = dd["rank"] + dd.pp          # NaN when P+ is RE/NEW (should not happen with Streams+ present)
        dd["weeks_on_chart"] = dd.weeks_on_chart - 1
        dd["streams_change"] = np.nan; dd["rank_change_txt"] = None; dd["peak"] = np.nan
        dd["week_end_thursday"] = wk - pd.Timedelta(days=7)
        dd["source"] = "derived_from_next_week_page_" + src
        dd["quality"] = np.where(dd["rank"].notna(), "derived_next_week", "derived_next_week_rank_unknown")
        derived.append(dd.drop(columns="pp"))

caps = pd.DataFrame(caps); caps.to_csv(os.path.join(INT, "g03_captures.csv"), index=False)
direct = pd.concat(direct, ignore_index=True); derived = pd.concat(derived, ignore_index=True)
print("captures parsed", len(caps), "| zero-row captures", int((caps.n_rows == 0).sum()))
print(caps.groupby("region").agg(n=("file", "size"), weeks=("week_end_thursday", "nunique")))
print("row-count distribution of captures:", caps.n_rows.value_counts().to_dict())
bad_wd = direct[direct.week_end_thursday.dt.weekday != 3].week_end_thursday.dt.strftime("%Y-%m-%d").unique()
print("capture weeks that are not a Thursday:", list(bad_wd))

# --- consistency across captures of the same week (same track -> same streams?)
k = ["region", "week_end_thursday", "track_id"]
g = direct.groupby(k).streams.agg(["nunique", "size"])
print("direct cells seen in >1 capture:", int((g["size"] > 1).sum()), "| with conflicting streams:", int((g["nunique"] > 1).sum()))
# best direct capture per week = most rows, then latest
best = (direct.groupby(["region", "week_end_thursday", "capture_ts"]).size().rename("n").reset_index()
        .sort_values(["region", "week_end_thursday", "n", "capture_ts"]).groupby(["region", "week_end_thursday"]).tail(1))
D = direct.merge(best[["region", "week_end_thursday", "capture_ts"]], on=["region", "week_end_thursday", "capture_ts"])
# --- derived vs direct check
bestd = (derived.groupby(["region", "week_end_thursday", "capture_ts"]).size().rename("n").reset_index()
         .sort_values(["region", "week_end_thursday", "n", "capture_ts"]).groupby(["region", "week_end_thursday"]).tail(1))
V = derived.merge(bestd[["region", "week_end_thursday", "capture_ts"]], on=["region", "week_end_thursday", "capture_ts"])
chk = V.merge(D[k + ["rank", "streams"]], on=k, suffixes=("", "_direct"))
print("derived-vs-direct: cells", len(chk), "| streams equal", int((chk.streams == chk.streams_direct).sum()),
      "| rank equal", int((chk["rank"] == chk.rank_direct).sum()), "of", int(chk["rank"].notna().sum()), "with derived rank")
bad = chk[(chk.streams != chk.streams_direct)]
if len(bad):
    print(bad[k + ["title", "streams", "streams_direct", "rank", "rank_direct"]].head(15).to_string())
# --- assemble: direct weeks, plus derived rows for weeks without a direct capture
dw = set(zip(D.region, D.week_end_thursday))
V2 = V[[(r, w) not in dw for r, w in zip(V.region, V.week_end_thursday)]]
A = pd.concat([D, V2], ignore_index=True)
A.to_parquet(os.path.join(INT, "g03_chart_rows.parquet"), index=False)
cov = A.groupby(["region", "week_end_thursday"]).agg(n=("track_id", "size"), q=("quality", "first")).reset_index()
for reg in REGIONS:
    c = cov[cov.region == reg]
    allw = pd.date_range("2022-12-22", c.week_end_thursday.max(), freq="W-THU")
    for lo, hi in (("2022-12-22", "2025-09-25"), ("2025-10-02", "2026-12-31")):
        w = [x for x in allw if pd.Timestamp(lo) <= x <= pd.Timestamp(hi)]
        cc = c[c.week_end_thursday.isin(w)]
        print(reg, lo, hi, "weeks", len(w), "direct", int((cc.q == "direct").sum()), "derived-only", int((cc.q != "direct").sum()),
              "none", len(w) - len(cc))
        if lo.startswith("2025-10"):
            print("   derived-only:", [(str(a.date()), int(b)) for a, b in zip(cc[cc.q != "direct"].week_end_thursday, cc[cc.q != "direct"].n)])
            print("   none:", [str(x.date()) for x in w if x not in set(cc.week_end_thursday)])
