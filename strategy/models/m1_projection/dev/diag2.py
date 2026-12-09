import sys; sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m1_projection")
import pandas as pd, numpy as np
pd.set_option("display.width",250); pd.set_option("display.max_columns",60); pd.set_option("display.max_rows",300)
from backtest import data, pit
import model as M
raw = pd.read_parquet(M.RAW_TRAIN_PATH)
o = data.load_outcomes()[["market_id","won"]]
x = raw.merge(o, on="market_id")
for eid, ks in ((139458,[0,1]),(200458,[0,1]),(388959,[0,1]),(489418,[0,1,2]),(928092,[0,1])):
    d = x[(x.event_id==eid)&(x.feed=="fast")&x.days_known.isin(ks)]
    print(eid, data.get_event(eid).tracking_week_fri.date())
    print(d[["days_known","song_key","won","cls","basis","p_raw","p_other_raw","proj_total","known_wtd","sim_top_song"]].sort_values(["days_known","p_raw"],ascending=[True,False]).groupby("days_known").head(5).round(3).to_string())
ev = data.get_event(388959)
r = M._new_entry_ratios(pd.Timestamp("2026-04-18 12:00"), ev, None)
print(len(r), np.round(np.quantile(r,[.1,.25,.5,.75,.9,.95,.99]),3), (r>1).mean(), (r>0.9).mean())
