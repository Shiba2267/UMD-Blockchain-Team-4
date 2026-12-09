import sys
ROOT = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from backtest import data, pit
pd.set_option("display.width", 280); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 300)
t = pd.read_csv(ROOT+"/models/m3_market_blend/trades_all_runs.csv")
ev_int = [111963, 153446, 341004, 438484, 98168, 250298, 1121443]
cols = ["feed","event_id","market_id","label","days_known","decision_time_utc","p_model","mid","price","exec_source","cost_usd","won","pnl_usd"]
x = t[(t.trigger=="exec") & (t.threshold==0.05) & t.event_id.isin(ev_int)]
print("===== m3 exec 0.05"); print(x[cols].to_string())
ev = data.load_events().set_index("event_id"); fri = ev.loc[111963,"tracking_week_fri"]
for feed, tt in (("fast", fri+pd.Timedelta(days=6,hours=14,minutes=30)), ("kworb", fri+pd.Timedelta(days=6,hours=20,minutes=15))):
    sk = pit.streams_known(111963, tt, feed)
    c = sk[(sk.song_key=="lastchristmas|wham")][["stream_date","streams","flag","method","quality","pit_safe"]]
    print(feed, tt); print(c.to_string())
    w = pit.week_to_date(111963, tt, feed); print(w.head(3)[["song_key","wtd_streams","complete","wtd_rank_complete"]].to_string())
# preds around 111963 dk=6
for m in ("m1_projection","m2_dynamics","m3_market_blend"):
    p = pd.read_parquet(f"{ROOT}/models/{m}/preds.parquet")
    q = p[(p.event_id==111963)&(p.days_known>=5)&(p.market_id.isin([972970]))][["feed","days_known","market_id","p_model"]]
    print(m, q.to_string(index=False).replace("\n"," | "))
g = pd.read_parquet(ROOT + "/backtest/out/decision_grid.parquet")
print(g[(g.event_id==111963)&(g.days_known>=5)&(g.mid>0.02)][["feed","days_known","label","mid","coherent","exec_yes_buy","exec_yes_buy_source"]].to_string())
# End of Beginning cells before 153446
d = data._raw_daily_song()
e = d[d.song_key.str.startswith("endofbeginning") & (d.stream_date>="2026-01-01") & (d.stream_date<="2026-01-11")]
print(e[["stream_date","song_key","streams","flag","method","quality"]].to_string())
# 98168 Fate of Ophelia: keep vs mask preds (m1, m2, m3)
import os
for m, f in (("m1","m1_projection/out/preds_mask_approx.parquet"),("m2","m2_dynamics/preds_mask.parquet"),("m3","m3_market_blend/preds_mask_approx.parquet")):
    a = pd.read_parquet(f"{ROOT}/models/{f}"); b = pd.read_parquet(f"{ROOT}/models/{os.path.dirname(f).split('/')[0]}/preds.parquet")
    k = ["event_id","market_id","feed","days_known"]
    z = b[k+["p_model"]].merge(a[k+["p_model"]], on=k, suffixes=("_keep","_mask"))
    z["d"] = z.p_model_mask - z.p_model_keep
    print(m, "rows", len(z), "|d|>0.01:", int((z.d.abs()>0.01).sum()), "events:", z[z.d.abs()>0.01].event_id.nunique(), "max", z.d.abs().max())
    print(z[(z.event_id==98168)&(z.market_id==836978)].sort_values(["feed","days_known"]).to_string(index=False))
