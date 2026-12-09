"""Seasonality (holiday songs) and release-timing effects from repo data only."""
import pandas as pd, numpy as np, re
pd.set_option('display.width',250,'display.max_rows',400,'display.max_columns',30)
s=pd.read_csv(r"YoutubeSpotify-data/spotify_daily.csv",parse_dates=['date'])
HOL=re.compile(r"christmas|xmas|santa|jingle|snow|sleigh|navidad|mistletoe|holly jolly|rudolph|winter wonderland|wonderful time|underneath the tree|noel|feliz|merry|reindeer|frosty|carol of|silent night|holy night|deck the|chestnuts|baby please come home|like it's christmas|it's beginning to look|most wonderful|fairytale of new york|one more sleep|driving home|little saint nick|let it snow|sleigh",re.I)
s['hol']=s.title.fillna('').str.contains(HOL)
print('holiday titles matched:', sorted(s[s.hol].title.unique())[:80], len(s[s.hol].title.unique()))
# daily holiday stats
def daily(g):
    h=g[g.hol]; nh=g[~g.hol]
    return pd.Series({'n_rows':len(g),'hol_top10':int((h['rank']<=10).sum()),'hol_top50':int((h['rank']<=50).sum()),
        'hol_share_top50':h[h['rank']<=50].streams.sum()/max(g[g['rank']<=50].streams.sum(),1),
        'best_hol_rank':h['rank'].min() if len(h) else np.nan,'best_hol_streams':h.streams.max() if len(h) else np.nan,
        'best_hol':h.sort_values('streams').title.iloc[-1] if len(h) else '','best_nonhol_streams':nh.streams.max(),'best_nonhol':nh.sort_values('streams').title.iloc[-1]})
d=s.groupby('date').apply(daily)
d['ratio']=d.best_hol_streams/d.best_nonhol_streams
w=d.loc['2025-10-25':'2026-01-10']
print('\n--- holiday daily 2025 season (every 3rd day + key) ---')
print(w.iloc[::3][['n_rows','hol_top10','hol_top50','hol_share_top50','best_hol_rank','best_hol','ratio']].round(3).to_string())
for th,lab in [(50,'first day a holiday song in top50'),(10,'first in top10'),(1,'first #1')]:
    x=w[w.best_hol_rank<=th]; print(lab, x.index.min().date() if len(x) else None, '| last day', x.index.max().date() if len(x) else None)
print('first day holiday ratio>1:', w[w.ratio>1].index.min(), 'last:', w[w.ratio>1].index.max())
print('peak hol_top10 count:', w.hol_top10.max(), 'on', w.hol_top10.idxmax().date(), '| peak share top50', round(w.hol_share_top50.max(),3))
print('\n--- 2026 season so far (data ends 2026-11-07) ---')
print(d.loc['2026-10-25':][['n_rows','hol_top10','hol_top50','hol_share_top50','best_hol_rank','best_hol','ratio']].round(3).to_string())
print('same calendar dates 2025:'); print(d.loc['2025-10-25':'2025-11-07'][['n_rows','hol_top50','best_hol_rank','best_hol','ratio']].round(3).to_string())
# per-song holiday trajectories: streams by date for top 6 holiday songs
top=s[s.hol].groupby('title').streams.max().sort_values(ascending=False).head(8).index
pv=s[s.title.isin(top)&(s.date>='2025-11-01')&(s.date<='2026-01-05')].pivot_table(index='date',columns='title',values='streams',aggfunc='max')
print('\n--- top holiday songs streams (M), weekly samples ---'); print((pv.iloc[::5]/1e6).round(2).to_string())
pv.to_csv(r"strategy/data_ext/probe_leading/holiday_song_daily_streams_2025.csv")
d.to_csv(r"strategy/data_ext/probe_leading/holiday_daily_summary.csv")
# growth rates: day-over-day growth of top holiday song by week in Nov/Dec
aiw=s[s.title.str.contains('All I Want for Christmas',case=False,na=False)].groupby('date').streams.max()
lc=s[s.title.str.contains('Last Christmas',case=False,na=False)].groupby('date').streams.max()
for nm,x in [('AIWFCIY',aiw),('Last Christmas',lc)]:
    x=x.loc['2025-11-01':'2026-01-05']
    print(nm,'first date in data',x.index.min().date(),'peak',int(x.max()),'on',x.idxmax().date(), '| Dec1',x.get(pd.Timestamp('2025-12-01')),'Dec15',x.get(pd.Timestamp('2025-12-15')),'Dec24',x.get(pd.Timestamp('2025-12-24')),'Dec25',x.get(pd.Timestamp('2025-12-25')),'Dec26',x.get(pd.Timestamp('2025-12-26')),'Jan1',x.get(pd.Timestamp('2026-01-01')))

# ---------- weekly (Fri-Thu) sums and release timing ----------
s['wk_end']=s.date+pd.to_timedelta((3-s.date.dt.dayofweek)%7,unit='D')  # Thursday ending the Fri-Thu week
wk=s.groupby(['wk_end','track_id']).agg(streams=('streams','sum'),days=('date','nunique'),title=('title','first'),artist=('artist','first'),hol=('hol','first')).reset_index()
first=s.groupby('track_id').date.min().rename('first_date')
wk=wk.join(first,on='track_id')
wk['wrank']=wk.groupby('wk_end').streams.rank(ascending=False,method='first')
top1=wk[wk.wrank==1].set_index('wk_end').sort_index()
top2=wk[wk.wrank==2].set_index('wk_end').streams
top1['margin']=top1.streams/top2-1
top1['age_days_at_wk_start']=(top1.index-pd.Timedelta(days=6)-top1.first_date).dt.days
top1['changed']=top1.track_id!=top1.track_id.shift()
full=top1[(top1.days==7)&(top1.index>='2025-10-09')]
print('\n--- weekly #1 reconstructed from daily (Fri-Thu) ---')
print(full[['title','artist','streams','margin','age_days_at_wk_start','changed','hol']].round(3).to_string())
# compare with polymarket winners
m=pd.read_csv(r"polymarket-history/data/markets.csv"); m=m[(m.volume_shares>0)&(m.family=='spotify_global')&(m['rank']==1)&(m.won==1)]
m['wed']=pd.to_datetime(m.week_end_date).dt.tz_localize(None).dt.normalize()
def norm(x): return re.sub(r'[^a-z0-9]','',str(x).lower())
res=[]
for _,r in m.iterrows():
    for off in (0,1,2,3,4,5,6,7,8):
        th=r.wed-pd.Timedelta(days=off)
        if th.dayofweek==3: break
    cand={}
    for k in (0,7):
        t=th-pd.Timedelta(days=k)
        if t in top1.index: cand[k]=norm(top1.loc[t,'title'])
    res.append((r.wed.date(),r.wed.day_name(),r.song,th.date(),cand.get(0),cand.get(7),norm(r.song)==cand.get(0) or (cand.get(0) or 'x') in norm(r.song) or norm(r.song) in (cand.get(0) or 'x'),norm(r.song)==cand.get(7)))
R=pd.DataFrame(res,columns=['pm_week_end','dow','pm_winner','thu_on_or_before','recon_same_wk','recon_prev_wk','match_same','match_prev'])
print('\nPolymarket winner vs reconstructed weekly #1: match (week ending Thu on/before week_end_date)=',R.match_same.mean().round(3),' match prev week=',R.match_prev.mean().round(3),' n=',len(R))
print(R[~R.match_same].to_string())
print(R.dow.value_counts().to_dict())
# release timing
ch=full[full.changed]
print('\nweeks (full 7d) n=',len(full),' #1 changes=',int(full.changed.sum()))
print('of changes: new #1 was a debut (first seen within 1 day before wk start or during week):',int((ch.age_days_at_wk_start<=1).sum()),'| first seen 2-14d before:',int(((ch.age_days_at_wk_start>1)&(ch.age_days_at_wk_start<=14)).sum()),'| older:',int((ch.age_days_at_wk_start>14).sum()))
print(ch[['title','artist','first_date','age_days_at_wk_start','margin','hol']].to_string())
# debut day-of-week for songs whose first-day rank<=10 (excluding songs present on first data day)
fd=s.merge(first,on='track_id'); fd=fd[(fd.date==fd.first_date)&(fd.first_date>'2025-10-03')]
big=fd[fd['rank']<=10]
print('\nfirst-appearance in top10: n=',len(big),' by weekday:',big.date.dt.day_name().value_counts().to_dict())
big50=fd[fd['rank']<=50]; print('first-appearance in top50: n=',len(big50),' by weekday:',big50.date.dt.day_name().value_counts().to_dict())
# how often does a Friday top-1 debut win the week?  debut Friday rank vs weekly result
fri=fd[(fd.date.dt.dayofweek==4)&(fd['rank']<=5)].copy()
fri['wk_end']=fri.date+pd.Timedelta(days=6)
fri=fri.merge(wk[['wk_end','track_id','wrank','days']],on=['wk_end','track_id'])
fri=fri[fri.days==7]
print('\nFriday debuts with day-1 rank<=5 (n=%d): weekly rank distribution by debut-day rank'%len(fri))
print(fri.groupby('rank').agg(n=('wrank','size'),won_week=('wrank',lambda x:(x==1).sum()),median_wrank=('wrank','median')).to_string())
print(fri[['date','title','artist','rank','streams','wrank']].to_string())
# decay of debuts: ratio day7/day1 for Friday debuts in top 10
deb=fd[(fd.date.dt.dayofweek==4)&(fd['rank']<=10)][['track_id','first_date','streams','title']]
rows=[]
for _,r in deb.iterrows():
    x=s[(s.track_id==r.track_id)&(s.date>=r.first_date)&(s.date<r.first_date+pd.Timedelta(days=7))].set_index('date').streams
    if len(x)==7: rows.append((r.title,r.streams,x.sum()/r.streams,x.iloc[-1]/r.streams))
dd=pd.DataFrame(rows,columns=['title','d1','week_over_d1','d7_over_d1'])
print('\nFriday top-10 debuts with full 7d: n=',len(dd),' week_total/day1 quantiles:',dd.week_over_d1.quantile([.1,.25,.5,.75,.9]).round(2).to_dict(),' d7/d1 median',round(dd.d7_over_d1.median(),3))
# incumbents: week/ (7*friday) for non-debut #1s
inc=[]
for we,r in full.iterrows():
    if r.age_days_at_wk_start>14:
        x=s[(s.track_id==r.track_id)&(s.wk_end==we)].sort_values('date').streams
        inc.append(x.sum()/x.iloc[0])
print('incumbent (#1, age>14d) week_total/friday: n=',len(inc),' quantiles',np.round(np.quantile(inc,[.1,.5,.9]),2))
dd.to_csv(r"strategy/data_ext/probe_leading/friday_debut_decay.csv",index=False)
full.to_csv(r"strategy/data_ext/probe_leading/weekly_no1_reconstructed.csv")
