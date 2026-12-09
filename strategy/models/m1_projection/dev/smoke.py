import sys, time; sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m1_projection")
import pandas as pd, numpy as np
pd.set_option("display.width",250); pd.set_option("display.max_columns",60); pd.set_option("display.max_rows",300)
from backtest import data, pit, grid
import model as M
ev = data.load_events().sort_values("tracking_week_fri")
ids = [int(ev.event_id.iloc[i]) for i in (0, 4, 5, 30, 60)]
t=time.time()
raw = M.predict_raw(ids, verbose=True)
print(time.time()-t)
o = data.load_outcomes()[["market_id","won"]]
x = raw.merge(o, on="market_id")
for eid in ids:
    d = x[(x.event_id==eid)&(x.feed=="fast")]
    print(d.pivot_table(index=["song_key","won","cls"], columns="days_known", values="p_raw").round(3).to_string())
    print(d.groupby("days_known")[["p_other_raw","n_pool_weeks"]].first().T.round(3).to_string())
print(x.basis.value_counts())
# pool diagnostics
cx = M._ctx("fast","keep")
r = pd.concat(cx.pools.cache.values())
print(r.groupby(["cls","k"]).e.agg(["size","median","std"]).round(3).to_string())
lo = cx.holm.loso_residuals(); print(lo.groupby(["src","k"]).e.agg(["size","median","std"]).round(3).to_string())
print(np.round(cx.holm._prof[()],3))
