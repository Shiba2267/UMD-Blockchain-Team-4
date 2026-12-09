"""G02 daily snapshot - run ONCE A DAY after ~19:30 UTC (kworb publishes day D at about 19:00 UTC on D+1). Not scheduled.

What it saves (all under strategy/data_ext/spotify/raw_kworb/, every fetch logged in manifest.csv with fetched_at_utc + Last-Modified):
  charts/<UTC stamp>/{global_daily,us_daily,global_weekly,us_weekly}.html  (+ the four *_totals pages, used to map labels to ids)
  tracks/<kworb chart date>/<track_id>.html   for (a) every Polymarket contender of the OPEN events (Gamma API) plus all historical
                                              contender labels that still map to a live kworb id, and (b) the top-N of both daily pages
  gamma/open_events_<UTC date>.json           the open-event labels used

Usage:  python G02_daily_snapshot.py            snapshot + rebuild daily_recent_global_us.parquet
        python G02_daily_snapshot.py --top 200  also crawl the track page of every row of both daily charts (default 50)
        python G02_daily_snapshot.py --no-build snapshot only
Re-running on the same kworb chart date re-uses a chart snapshot younger than 3 h and only fetches missing track pages.
The two daily chart pages alone give the complete top 200 of the new day for both regions; the track pages add the
31-day history of contenders (self-healing if a day's run is skipped, for up to 31 days).
"""
import os, sys, subprocess
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from G02_common import *

TOP = int(sys.argv[sys.argv.index("--top") + 1]) if "--top" in sys.argv else 50


def main():
    cdir = fetch_chart_pages(with_totals=True, reuse_hours=3)
    dates = {p: parse_chart(os.path.join(cdir, p + ".html"))[0] for p in CHART_PAGES}
    key = dates["global_daily"]
    if dates["us_daily"] != key:
        log("WARNING: global_daily and us_daily show different chart dates", dates, "- kworb is mid-update; re-run later")
    log("chart dates", dates)
    C = build_catalog(cdir)
    L = all_labels(include_history=True, live=True)
    M = map_labels(L.label.unique(), C)
    src = L.groupby("label").label_source.agg(lambda x: ",".join(sorted(set(x)))).rename("label_sources")
    M = M.merge(src, on="label", how="left")
    out = os.path.join(SP, "g02_tables")
    os.makedirs(out, exist_ok=True)
    M.to_csv(os.path.join(out, f"snapshot_contender_ids_{key}.csv"), index=False)
    open_lab = M[M.label_sources.str.contains("gamma_open", na=False)]
    log(f"open-event labels {open_lab.label.nunique()} (unmatched: {sorted(open_lab[open_lab.match == 'unmatched'].label)})")
    ids = list(M.track_id.dropna().unique())
    for pg in ("global_daily", "us_daily"):
        _, d = parse_chart(os.path.join(cdir, pg + ".html"))
        ids += d[d.Pos <= TOP].track_id.tolist()
    ids = list(dict.fromkeys(ids))
    n = crawl_tracks(ids, key)
    log(f"snapshot for kworb chart date {key}: {len(ids)} track ids wanted, {n} fetched now")
    if "--no-build" not in sys.argv:
        subprocess.run([sys.executable, "-W", "ignore", os.path.join(os.path.dirname(os.path.abspath(__file__)), "G02_kworb_recent_daily.py"), "--build"], check=False)


if __name__ == "__main__":
    main()
