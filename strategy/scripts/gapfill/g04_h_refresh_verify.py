"""G04 refresh verification (2026-12-06): compares the rebuilt panel with the 2026-12-01 build kept in
data_ext/spotify/_backup_20261201_build/. No network. No model-vs-price content: stream data only.
Usage: python g04_h_refresh_verify.py"""
import os
import pandas as pd, numpy as np

SP = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/data_ext/spotify"
BK = SP + "/_backup_20261201_build"
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 200)

for name in ("global_daily_patched.parquet", "global_daily_song.parquet"):
    n = pd.read_parquet(f"{SP}/{name}"); o = pd.read_parquet(f"{BK}/{name}")
    print(f"\n== {name}: rows old {len(o)} new {len(n)} | max stream_date old {o.stream_date.max()} new {n.stream_date.max()}")
    print("flag counts new:", n.flag.value_counts().to_dict())
    key = ["stream_date", "track_id"] if "track_id" in n.columns and name.endswith("patched.parquet") else ["stream_date", "song_key"]
    j = o.merge(n, on=key, how="outer", suffixes=("_o", "_n"), indicator=True)
    print("cells only in old:", int((j._merge == "left_only").sum()), "| only in new:", int((j._merge == "right_only").sum()),
          "| both:", int((j._merge == "both").sum()))
    b = j[j._merge == "both"]
    ch = b[(b.streams_o.fillna(-1) != b.streams_n.fillna(-1))]
    print("cells in both with a different streams value:", len(ch), "| flag changed:", int((b.flag_o != b.flag_n).sum()))
    if len(ch):
        print(ch[key + ["streams_o", "streams_n", "flag_o", "flag_n"]].head(40).to_string(index=False))
    lo = j[j._merge == "left_only"]
    if len(lo):
        print("only-in-old sample:\n", lo[key + ["streams_o", "flag_o"]].head(20).to_string(index=False))
    new_days = n[n.stream_date > o.stream_date.max()]
    print("new days:", new_days.groupby("stream_date").agg(rows=("streams", "size"), with_value=("streams", "count")).to_string())

n = pd.read_csv(f"{SP}/global_contender_completeness.csv"); o = pd.read_csv(f"{BK}/global_contender_completeness.csv")
print("\n== global_contender_completeness.csv rows old", len(o), "new", len(n), "| events old", o.event_id.nunique(), "new", n.event_id.nunique())
for lab, d in (("old", o), ("new", n)):
    h = d[d.is_holdout == True]
    hv = h[h.is_void_event != True] if "is_void_event" in h else h
    print(lab, "holdout: events", h.event_id.nunique(), "| contender-weeks", len(h), "| non-void", len(hv), "| complete", int(hv.complete.sum()),
          "| complete_exact", int(hv.complete_exact.sum()), "| n_days_due", int(hv.n_days_due.sum()),
          "| not yet published days", int(hv.n_not_yet_published.sum()), "| unknown days", int(hv.n_missing_unknown.sum()))
h = n[n.is_holdout == True]
print(h.groupby(["title_date", "market_rank", "tracking_week_thu", "event_status"]).agg(
    n=("label", "size"), complete=("complete", "sum"), complete_exact=("complete_exact", "sum"), days_due=("n_days_due", "max"),
    not_yet=("n_not_yet_published", "max"), unknown=("n_missing_unknown", "sum"), off_chart=("n_missing_off_chart", "sum")).to_string())
bad = h[(h.complete != True)]
print("holdout contender-weeks not complete:", len(bad))
if len(bad):
    print(bad[["title_date", "market_rank", "label", "day_flags", "missing_dates", "quality"]].to_string(index=False))
print("holdout quality counts:", h.quality.value_counts().to_dict())
nh = n[n.is_holdout != True]; oh = o[o.is_holdout != True]
print("non-holdout quality counts new:", nh.quality.value_counts().to_dict())
print("non-holdout quality counts old:", oh.quality.value_counts().to_dict())

print("\n== weekly_recon_summary")
print(pd.read_csv(f"{BK}/g04_tables/weekly_recon_summary.csv").to_string(index=False))
print(pd.read_csv(f"{SP}/g04_tables/weekly_recon_summary.csv").to_string(index=False))
mn = pd.read_csv(f"{SP}/g04_tables/weekly_recon_mismatches_after.csv"); mo = pd.read_csv(f"{BK}/g04_tables/weekly_recon_mismatches_after.csv")
print("mismatch rows old", len(mo), "new", len(mn), "| columns", list(mn.columns))
wk = [c for c in mn.columns if "week" in c][0]
print("new mismatches by week:", mn[wk].value_counts().sort_index().tail(8).to_dict())
print(mn[mn[wk] >= "2026-11-20"].to_string(index=False))
ra = pd.read_csv(f"{SP}/g04_tables/weekly_recon_after_repair.csv"); rb = pd.read_csv(f"{BK}/g04_tables/weekly_recon_after_repair.csv")
print("recon_after columns", list(ra.columns))
wk2 = [c for c in ra.columns if "week" in c][0]
print("top-2 rows of the weeks >= 2026-11-19 (new):")
rk = [c for c in ra.columns if "rank" in c][0]
print(ra[(ra[wk2] >= "2026-11-19") & (ra[rk] <= 2)].to_string(index=False))
