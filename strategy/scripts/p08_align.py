"""Align Polymarket Billboard events with Hot 100 chart dates; verify winners; measure information-arrival timing."""
import pandas as pd, numpy as np, re, unicodedata
pd.set_option('display.width',260); pd.set_option('display.max_colwidth',45); pd.set_option('display.max_rows',300)
R=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"
m=pd.read_csv(R+r"\polymarket-history\data\markets.csv"); b=m[m.family=='billboard_hot100'].copy()
h=pd.read_csv(R+r"\strategy\data_ext\probe_billboard\hot100_weekly_2025-10_to_2026-11.csv")
def chart_date(t):
    mm=re.search(r'Week of (\w+ \d+)',t); return pd.to_datetime(mm.group(1)+' 2026').strftime('%Y-%m-%d')
b['chart_date']=b.event_title.map(chart_date)
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).lower().replace('\ufffd',"'"); s=re.sub(r"[^a-z0-9 ]",'',s.replace("'",'')); return s.strip()
b['song_n']=b.song.map(norm); h['song_n']=h.song.map(norm)
ev=b.drop_duplicates('event_id')[['event_id','rank','chart_date','week_end_date','closed']]
print('chart_date weekday counts:',pd.to_datetime(ev.chart_date).dt.day_name().value_counts().to_dict())
print('chart dates not in mirror:',sorted(set(ev.chart_date)-set(h.chart_date)))
ev['wed_minus_chart_days']=(pd.to_datetime(ev.week_end_date)-pd.to_datetime(ev.chart_date)).dt.days
print('week_end_date - chart_date (days):',ev.wed_minus_chart_days.value_counts().sort_index().to_dict())
print('week_end_date weekday:',pd.to_datetime(ev.week_end_date).dt.day_name().value_counts().to_dict())
allsat=pd.date_range('2026-01-17','2026-11-21',freq='7D').strftime('%Y-%m-%d')
for r in (1,2):
    have=set(ev[ev['rank']==r].chart_date); print(f'rank {r}: events {len(have)}; missing Saturdays in span:',[d for d in allsat if d not in have and d>=min(have)])
# winners
res=[]
for (eid,r,cd),g in b[b.closed==1].groupby(['event_id','rank','chart_date']):
    w=g[g.won==1]
    act=h[(h.chart_date==cd)&(h.this_week==r)]
    a=act.iloc[0] if len(act) else None
    listed=g[g.volume_shares>0]
    actual_listed = a is not None and (a.song_n in set(g.song_n))
    res.append(dict(chart_date=cd,rank=r,pm_winner=w.label.iloc[0] if len(w) else None,bb_song=a.song if a is not None else None,bb_artist=a.artist if a is not None else None,
        match=(a is not None and len(w) and (norm(w.song.iloc[0])==a.song_n or (w.label.iloc[0]=='Other' and not actual_listed))),actual_named=actual_listed,
        lw=a.last_week if a is not None else None,woc=a.weeks_on_chart if a is not None else None))
res=pd.DataFrame(res).sort_values(['chart_date','rank'])
print(res.to_string())
print('match rate',res.match.mean(),len(res)); print('mismatches:\n',res[~res.match.astype(bool)])
print('#1 events: actual was LW #1 (incumbent holds):',(res[res['rank']==1].lw==1).mean(), ' debut (lw null):',res[res['rank']==1].lw.isna().mean(), 'n',len(res[res['rank']==1]))
print('#2 events: actual was LW #2:',(res[res['rank']==2].lw==2).mean(),' debut:',res[res['rank']==2].lw.isna().mean(),'n',len(res[res['rank']==2]))
res.to_csv(R+r"\strategy\data_ext\probe_billboard\pm_vs_billboard_winners.csv",index=False)
# timing
p=pd.read_csv(R+r"\polymarket-history\data\prices_billboard_hot100.csv")
p['t']=pd.to_datetime(p.ts,unit='s',utc=True)
out=[]
for (eid,r,cd),g in b[b.closed==1].groupby(['event_id','rank','chart_date']):
    w=g[g.won==1]
    if not len(w): continue
    mid=w.market_id.iloc[0]; pp=p[p.market_id==mid].sort_values('ts')
    if pp.empty: out.append(dict(chart_date=cd,rank=r,n=0)); continue
    below=pp[pp.yes_price<0.9]
    t90=pp[pp.ts>below.ts.max()].t.min() if len(below) else pp.t.min()
    sat=pd.Timestamp(cd,tz='UTC')
    def px(ts):
        q=pp[pp.t<=ts]; return q.yes_price.iloc[-1] if len(q) else np.nan
    # tracking week ends Thu (sat-9 days .. sat-9): chart dated Sat S covers Fri S-15 .. Thu S-9
    thu_end=pd.Timestamp(cd,tz='America/New_York')-pd.Timedelta(days=8)  # Fri 00:00 ET after tracking week ends
    out.append(dict(chart_date=cd,rank=r,n=len(pp),first_px_utc=pp.t.min(),last_px_utc=pp.t.max(),close_utc=w.close_time_utc.iloc[0],
        t90_et=t90.tz_convert('America/New_York') if pd.notna(t90) else None,
        px_open=pp.yes_price.iloc[0],px_track_end=px(thu_end),px_sun_noon_et=px(pd.Timestamp(cd,tz='America/New_York')-pd.Timedelta(days=6)+pd.Timedelta(hours=12)),
        px_mon_9am_et=px(pd.Timestamp(cd,tz='America/New_York')-pd.Timedelta(days=5)+pd.Timedelta(hours=9)),
        open_vs_track_start_d=round((pp.t.min()-(thu_end-pd.Timedelta(days=7))).total_seconds()/86400,1)))
o=pd.DataFrame(out)
o['t90_dow']=o.t90_et.map(lambda x:x.strftime('%a %H:%M') if pd.notna(x) else None)
o['t90_days_before_sat']=o.apply(lambda r_:(pd.Timestamp(r_.chart_date,tz='America/New_York')-r_.t90_et).total_seconds()/86400 if pd.notna(r_.t90_et) else np.nan,axis=1)
o['close_et']=pd.to_datetime(o.close_utc,utc=True).dt.tz_convert('America/New_York').dt.strftime('%a %m-%d %H:%M')
print(o[['chart_date','rank','n','open_vs_track_start_d','px_open','px_track_end','px_sun_noon_et','px_mon_9am_et','t90_dow','t90_days_before_sat','close_et']].round(3).to_string())
print('t90 weekday dist:',o.t90_et.dropna().map(lambda x:x.strftime('%a')).value_counts().to_dict())
print('close weekday dist (ET):',pd.to_datetime(o.close_utc,utc=True).dt.tz_convert('America/New_York').dt.day_name().value_counts().to_dict())
print('open_vs_track_start_d describe:',o.open_vs_track_start_d.describe().round(2).to_dict())
for c in ['px_open','px_track_end','px_sun_noon_et','px_mon_9am_et']:
    print(c,'winner px: median',round(o[c].median(),3),'mean',round(o[c].mean(),3),'share<0.5',round((o[c]<0.5).mean(),3),'share<0.9',round((o[c]<0.9).mean(),3),'n',o[c].notna().sum())
o.to_csv(R+r"\strategy\data_ext\probe_billboard\pm_billboard_timing.csv",index=False)
