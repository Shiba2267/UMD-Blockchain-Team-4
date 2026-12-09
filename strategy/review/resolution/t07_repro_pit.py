"""Post-fix evidence for findings 3, 4, 5, 8 (pit) and 6 (cost table). Training data only."""
import sys
sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
import pandas as pd
from backtest import data, pit, grid
ev = data.load_events()
# F3
d = data._raw_daily_song()
a = d[d["flag"].eq("derived_approx") & ~d["is_holdout_week"]]
print("F3 derived_approx cells (training weeks):", len(a), "in", a["week_end_thursday"].nunique(), "weeks")
tot = {"early_keep_unsafe": 0, "early_mask_missing": 0, "early_n": 0, "late_safe": 0, "late_n": 0}
for W, g in a.groupby("week_end_thursday"):
    keys = set(g["song_key"])
    for lab, t in (("early", W + pd.Timedelta(days=4, hours=21)), ("late", W + pd.Timedelta(days=15, hours=21))):
        hk = pit.daily_history(t, "kworb", song_keys=keys, start=W - pd.Timedelta(days=6))
        hm = pit.daily_history(t, "kworb", song_keys=keys, start=W - pd.Timedelta(days=6), approx_policy="mask")
        idx = hk.merge(g[["song_key", "stream_date"]], on=["song_key", "stream_date"])
        im = hm.merge(g[["song_key", "stream_date"]], on=["song_key", "stream_date"])
        if lab == "early":
            tot["early_n"] += len(idx); tot["early_keep_unsafe"] += int((~idx["pit_safe"]).sum()); tot["early_mask_missing"] += int(im["streams"].isna().sum())
        else:
            tot["late_n"] += len(idx); tot["late_safe"] += int(idx["pit_safe"].sum())
print("F3 week_end+4d21h: cells", tot["early_n"], "pit_safe False under keep", tot["early_keep_unsafe"], "masked under mask", tot["early_mask_missing"],
      "| week_end+15d21h: cells", tot["late_n"], "pit_safe True", tot["late_safe"])
# F4
print("F4 weekly_knowable_time(2026-03-05) =", pit.weekly_knowable_time("2026-03-05"), "| 2026-02-26 =", pit.weekly_knowable_time("2026-02-26"))
for t in ("2026-03-07 12:00", "2026-03-09 08:00"):
    w = pit.weekly_history(pd.Timestamp(t))
    c = [x for x in w.columns if "week" in x][0]
    print("   weekly_history at", t, "max", c, "=", pd.to_datetime(w[c]).max().date())
# F5
e = ev[(ev["week_key"].astype(str).str[:10] == "2025-12-25")].iloc[0]
for feed in ("fast", "kworb"):
    for pol in ("keep", "mask"):
        s = pit.streams_known(int(e["event_id"]), pd.Timestamp("2025-12-26 23:00"), feed, approx_policy=pol)
        r = s[(s["stream_date"] == "2025-12-24") & s["title"].astype(str).str.contains("Last Christmas")]
        print("F5", feed, pol, "streams", r["streams"].tolist(), "pit_safe", r["pit_safe"].tolist())
# F8
g = grid.load_grid(timing="base")
n_bad = n_calls = 0
for eid in (290185,):
    for (feed, t), _ in g[g["event_id"] == eid].groupby(["feed", "decision_time_utc"]):
        s = pit.streams_known(eid, t, feed); n_calls += 1
        n_bad += int((s["flag"].eq("missing") & ~s["is_listed"]).sum())
print("F8 event 290185:", n_calls, "decision times, 'missing' rows of songs not listed at t:", n_bad)
# F6
st = pd.read_csv(data.OUT / "spread_table.csv")
print("F6 spread table columns:", list(st.columns)); print(st.to_string())
