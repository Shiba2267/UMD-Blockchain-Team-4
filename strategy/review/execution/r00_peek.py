import pandas as pd, numpy as np
pd.set_option("display.width",250); pd.set_option("display.max_columns",80); pd.set_option("display.max_rows",200)
S="C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/"
D=S+"data_ext/"
em=pd.read_csv(D+"pm/event_master.csv")
em=em[em.family=="spotify_global"]
print(em.columns.tolist())
tr=em[(em.is_holdout==False)]
print(tr[["event_id","rank","title_date","status","fee_flag","fee_rate","other_won","late_chart_flag","resolution_time_utc","taker_usd","contested_taker_usd","winner_label"]].to_string())
mm=pd.read_csv(D+"pm/market_master.csv",dtype={"yes_token_id":str,"no_token_id":str})
print(mm.columns.tolist())
ma=pd.read_parquet(D+"pm/markets_all.parquet")
ma=ma[ma.event_id.isin(tr.event_id)]
print(ma.groupby(["fees_enabled","fee_type","fee_rate"],dropna=False).size())
print(ma.groupby("event_id").fees_enabled.agg(["mean","size"]).query("mean>0 and mean<1"))
tp=pd.read_parquet(D+"pm/tape_all_roles.parquet")
print(tp.columns.tolist()); 
tp=tp[tp.event_id.isin(tr.event_id)]
print(len(tp)); print(tp.head(3).T)
print(tp.groupby(["is_taker","side","outcome","yes_dir"]).size())
g=pd.read_parquet(S+"backtest/out/decision_grid.parquet")
print(g.shape, g.is_holdout.any()); print(g.iloc[0].T)
bk=pd.concat([pd.read_parquet(D+"live/books/2026-12-01.parquet"),pd.read_parquet(D+"live/books/2026-12-07.parquet")])
print(bk.shape); print(bk.groupby([bk.ts_utc.astype(str).str[:13],"family"]).size().unstack())
print(bk.columns.tolist())
