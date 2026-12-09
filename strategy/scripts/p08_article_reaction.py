import sys; sys.stdout.reconfigure(encoding="utf-8",errors="replace")
import pandas as pd, numpy as np, re, json, os
pd.set_option('display.width',250)
R=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"; D=R+r"\strategy\data_ext\probe_billboard"
a=pd.read_csv(D+r"\bb_article_publish_times.csv"); a['pub']=pd.to_datetime(a.published,utc=True)
m=pd.read_csv(R+r"\polymarket-history\data\markets.csv"); b=m[m.family=='billboard_hot100'].copy()
b['chart_date']=b.event_title.map(lambda t: pd.to_datetime(re.search(r'Week of (\w+ \d+)',t).group(1)+' 2026').strftime('%Y-%m-%d'))
p=pd.read_csv(R+r"\polymarket-history\data\prices_billboard_hot100.csv"); p['t']=pd.to_datetime(p.ts,unit='s',utc=True)
rows=[]
for _,r in a.iterrows():
    for rk in (1,2):
        w=b[(b.chart_date==r.chart_date)&(b['rank']==rk)&(b.won==1)]
        if w.empty: continue
        pp=p[p.market_id==w.market_id.iloc[0]].sort_values('t')
        if pp.empty: rows.append(dict(chart_date=r.chart_date,rank=rk,winner=w.label.iloc[0],note='no price rows')); continue
        def px(dt):
            q=pp[pp.t<=r['pub']+pd.Timedelta(minutes=dt)]; return q.yes_price.iloc[-1] if len(q) else np.nan
        rows.append(dict(chart_date=r.chart_date,rank=rk,winner=w.label.iloc[0][:28],pub_utc=r['pub'].strftime('%a %H:%M'),pub_et=r['pub'].tz_convert('America/New_York').strftime('%a %H:%M'),
            **{f'px{dt:+d}m':px(dt) for dt in (-1440,-180,-60,-10,10,30,60,180)},close_utc=w.close_time_utc.iloc[0],
            close_lag_h=round((pd.Timestamp(w.close_time_utc.iloc[0],tz='UTC')-r['pub']).total_seconds()/3600,2),last_px_lag_h=round((pp.t.max()-r['pub']).total_seconds()/3600,2)))
print(pd.DataFrame(rows).to_string())
# fee fields
for f in ['gamma_billboard-hot-100-1-song-week-of-november-14.json','gamma_billboard-hot-100-1-song-week-of-june-13.json','gamma_billboard-1-song-week-of-january-17.json']:
    e=json.load(open(os.path.join(D,f),encoding='utf-8'))[0]; mk=e['markets'][0]
    print(f, {k:v for k,v in mk.items() if re.search('fee|Fee|rebate|spread|Spread|liquidity|bestBid|bestAsk|rewards|negRisk',k) and not isinstance(v,(list,))})
    print('  event keys w/ fee:',{k:v for k,v in e.items() if re.search('fee|Fee|negRisk',k)})
