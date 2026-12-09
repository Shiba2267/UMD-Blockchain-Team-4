"""G03 step d2: target weeks (>= 2025-10-02) still missing a rank after step d/e. The missing song is usually a one-week
entry (not on the chart in neighbouring weeks, so step d never crawled it). Find it on kworb's <region>_weekly_totals page
(snapshot saved by G02 in raw_kworb/charts/, or fetched here): Pk == missing rank and PkStreams between the two
neighbouring ranks' streams; fetch its track page into raw/kworb_track/. Then re-run g03_d_trackfill.py and g03_e_build.py."""
import os, re, glob
import pandas as pd
from g03_common import RAW, OUT, polite_get

TR = os.path.join(RAW, "kworb_track")
for reg in ("global", "us"):
    F = pd.read_parquet(os.path.join(OUT, f"weekly_top200_{reg}.parquet"))
    F = F[pd.to_datetime(F.week_end_thursday) >= "2025-10-02"]
    snaps = sorted(glob.glob(os.path.join(OUT, "raw_kworb", "charts", "*", f"{reg}_weekly_totals.html")) +
                   glob.glob(os.path.join(RAW, "kworb_live", f"{reg}_weekly_totals_*.html")))
    if not snaps:
        r = polite_get(f"https://kworb.net/spotify/country/{reg}_weekly_totals.html")
        fp = os.path.join(RAW, "kworb_live", f"{reg}_weekly_totals_{pd.Timestamp.utcnow():%Y%m%d%H%M%S}.html")
        open(fp, "wb").write(r.content); snaps = [fp]
    raw = open(snaps[-1], "rb").read().decode("utf-8", "replace")
    rows = []
    for tr in re.findall(r"<tr>(.*?)</tr>", raw, re.S):
        m = re.search(r"track/([A-Za-z0-9]{22})", tr)
        if not m:
            continue
        c = [re.sub(r"<[^>]+>", "", x).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        rows.append([m.group(1)] + c[:7])
    T = pd.DataFrame(rows, columns=["tid", "name", "wks", "t10", "pk", "x", "pkstreams", "total"])
    for c in ("wks", "pk", "pkstreams"):
        T[c] = pd.to_numeric(T[c].str.replace(",", ""), errors="coerce")
    for W, g in F.groupby("week_end_thursday"):
        s = g.dropna(subset=["rank"]).set_index("rank").streams
        for m in [i for i in range(1, 201) if i not in s.index]:
            hi = s.get(m - 1); lo = s.get(m + 1)
            c = T[(T.pk == m) & (~T.tid.isin(set(g.track_id)))]
            if hi is not None and not pd.isna(hi): c = c[c.pkstreams <= hi]
            if lo is not None and not pd.isna(lo): c = c[c.pkstreams >= lo]
            print(reg, W, "missing rank", m, "between", lo, hi, "candidates:", c[["tid", "name", "wks", "pkstreams"]].values.tolist(), flush=True)
            for t in c.tid:
                fp = os.path.join(TR, t + ".html")
                if os.path.exists(fp) and os.path.getsize(fp) > 3000:
                    continue
                r = polite_get(f"https://kworb.net/spotify/track/{t}.html", ok_min_len=1000)
                if r.status_code == 200:
                    open(fp, "wb").write(r.content)
print("done")
