import pandas as pd, numpy as np, glob
pd.set_option('display.width',250,'display.max_rows',200)
m=pd.read_csv(r"polymarket-history/data/markets.csv"); m=m[(m.volume_shares>0)&(m['rank']==1)]
h=pd.read_csv(r"strategy/data_ext/probe_leading/holiday_daily_summary.csv",index_col=0,parse_dates=True)
print(h.loc[['2025-11-07','2026-11-07'],['best_hol','best_hol_streams','best_nonhol','best_nonhol_streams','best_hol_rank']].to_string())
for fam in ['spotify_global','spotify_us','billboard_hot100']:
    mm=m[(m.family==fam)&(m.week_end_date>='2025-12-01')&(m.week_end_date<='2026-01-10')]
    if len(mm)==0: print(fam,'no events in Dec 2025'); continue
    p=pd.read_csv(f"polymarket-history/data/prices_{fam}.csv",usecols=['ts','market_id','yes_price']); p=p[p.market_id.isin(mm.market_id)]
    out=[]
    for mid,g in p.groupby('market_id'):
        g=g.sort_values('ts'); r=mm[mm.market_id==mid].iloc[0]; end=g.ts.max()
        def at(d): 
            x=g[g.ts<=end-d*86400]; return x.yes_price.iloc[-1] if len(x) else np.nan
        out.append((r.week_end_date[:10],r.label[:45],r.won,round(r.volume_shares),pd.to_datetime(g.ts.min(),unit='s').strftime('%m-%d'),g.yes_price.iloc[0],at(5),at(3),at(1),r.last_yes_price))
    o=pd.DataFrame(out,columns=['week_end','label','won','vol','first_px_day','px_first','px_T-5d','px_T-3d','px_T-1d','last']).sort_values(['week_end','vol'],ascending=[True,False])
    o=o.groupby('week_end').head(5)
    print('\n',fam); print(o.round(3).to_string().encode('ascii','replace').decode())
