import sys; sys.stdout.reconfigure(encoding="utf-8",errors="replace")
import pandas as pd, numpy as np, re, os, json, unicodedata
from bs4 import BeautifulSoup
pd.set_option('display.width',250); pd.set_option('display.max_rows',200)
R=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"; D=R+r"\strategy\data_ext\probe_billboard"
h=pd.read_csv(D+r"\hot100_weekly_2025-10_to_2026-11.csv")
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).lower().replace('\ufffd',"'").replace('’',"'"); return re.sub(r"[^a-z0-9 ]",'',s.replace("'",'')).strip()
# 1) mirror vs billboard.com
for f,cd in [('bb_hot100_2026-11-14.html','2026-11-14'),('bb_hot100_2026-01-17.html','2026-01-17'),('bb_hot100_current.html','2026-11-28')]:
    s=BeautifulSoup(open(os.path.join(D,f),encoding='utf-8',errors='replace').read(),'html.parser'); rows=[]
    for c in s.select('div.o-chart-results-list-row-container'):
        ul=c.select_one('ul.o-chart-results-list-row'); t=ul.select_one('h3#title-of-a-story')
        nums=[x.get_text(strip=True) for x in ul.select('li.o-chart-results-list__item > span.c-label')]
        rows.append(dict(this_week=int(nums[0]),song=t.get_text(strip=True),lw=nums[2],peak=nums[3],woc=nums[-2] if len(nums)==10 else nums[-1]))
    bb=pd.DataFrame(rows); g=h[h.chart_date==cd].merge(bb,on='this_week',suffixes=('_gh','_bb'))
    g['lw_gh']=g.last_week.map(lambda x:'-' if pd.isna(x) else str(int(x)))
    print(cd,'rows',len(g),'title match',(g.song_gh.map(norm)==g.song_bb.map(norm)).sum(),'LW match',(g.lw_gh==g.lw).sum(),'peak match',(g.peak_position.astype(str)==g.peak).sum(),'WoC match',(g.weeks_on_chart.astype(str)==g.woc).sum())
    if cd=='2026-11-14': bb.assign(chart_date=cd).to_csv(D+r"\bb_hot100_2026-11-14_parsed.csv",index=False)
# 2) stale-copy check in mirror
piv={d:tuple(g.sort_values('this_week').song) for d,g in h.groupby('chart_date')}
ds=sorted(piv); print('identical consecutive weeks:',[ (a,b) for a,b in zip(ds,ds[1:]) if piv[a]==piv[b]])
# internal consistency: last_week of week t equals this_week of t-1
bad=0;tot=0
for a,b in zip(ds,ds[1:]):
    pa=h[h.chart_date==a].set_index(h[h.chart_date==a].song.map(norm)+'|'+h[h.chart_date==a].artist.map(norm)).this_week.to_dict()
    for _,r in h[h.chart_date==b].iterrows():
        k=norm(r.song)+'|'+norm(r.artist)
        if pd.notna(r.last_week):
            tot+=1; bad+= (pa.get(k)!=r.last_week)
print('last_week consistency: checked',tot,'mismatch',bad)
print('date spacing days:',pd.Series(pd.to_datetime(ds)).diff().dt.days.value_counts().to_dict())
# 3) wiki cross-check of #1
w=open(D+r"\wiki_2026_raw.txt",encoding='utf-8').read()
# 4) chart dynamics 2025-10..: #1 & #2 persistence
n1=h[h.this_week==1].sort_values('chart_date'); print('#1 by weeks:',n1.song.value_counts().to_dict())
print('share weeks #1 == prior #1:',round((n1.last_week==1).mean(),3),'| new #1 was debut:',round(n1.last_week.isna().mean(),3),'| new #1 came from LW#2:',round((n1.last_week==2).mean(),3),'| from LW 3+:',round((n1.last_week>2).mean(),3),'n',len(n1))
n2=h[h.this_week==2]; print('share #2 == prior #2:',round((n2.last_week==2).mean(),3),'from #1:',round((n2.last_week==1).mean(),3),'debut:',round(n2.last_week.isna().mean(),3),'from 3-5:',round(n2.last_week.between(3,5).mean(),3),'from 6+:',round((n2.last_week>5).mean(),3))
# 5) incumbent price vs outcome
m=pd.read_csv(R+r"\polymarket-history\data\markets.csv"); b=m[(m.family=='billboard_hot100')&(m.closed==1)].copy()
b['chart_date']=b.event_title.map(lambda t: pd.to_datetime(re.search(r'Week of (\w+ \d+)',t).group(1)+' 2026').strftime('%Y-%m-%d')); b['song_n']=b.song.map(norm)
p=pd.read_csv(R+r"\polymarket-history\data\prices_billboard_hot100.csv"); p['t']=pd.to_datetime(p.ts,unit='s',utc=True)
hh=h.assign(song_n=h.song.map(norm)); rows=[]
for (cd,rk),g in b.groupby(['chart_date','rank']):
    prev=(pd.Timestamp(cd)-pd.Timedelta(days=7)).strftime('%Y-%m-%d'); inc=hh[(hh.chart_date==prev)&(hh.this_week==rk)]
    if inc.empty: continue
    x=g[g.song_n==inc.song_n.iloc[0]]
    if x.empty: rows.append(dict(chart_date=cd,rank=rk,incumbent=inc.song.iloc[0],listed=False)); continue
    pp=p[p.market_id==x.market_id.iloc[0]].sort_values('t'); 
    def px(ts):
        q=pp[pp.t<=ts]; return q.yes_price.iloc[-1] if len(q) else np.nan
    sat=pd.Timestamp(cd,tz='America/New_York')
    op=pd.Timestamp(g.open_time_utc.min(),tz='UTC')
    rows.append(dict(chart_date=cd,rank=rk,incumbent=inc.song.iloc[0][:22],listed=True,won=int(x.won.iloc[0]),px_open24h=px(op+pd.Timedelta(hours=24)),px_wed_noon=px(sat-pd.Timedelta(days=10)+pd.Timedelta(hours=12)),px_fri_after=px(sat-pd.Timedelta(days=8)),px_mon9=px(sat-pd.Timedelta(days=5)+pd.Timedelta(hours=9)),opened_before_wed=op< sat-pd.Timedelta(days=10)+pd.Timedelta(hours=12)))
o=pd.DataFrame(rows); o.to_csv(D+r"\incumbent_price_vs_outcome.csv",index=False)
for rk in (1,2):
    q=o[(o['rank']==rk)&(o.listed)]
    print(f'rank {rk}: incumbent listed {len(q)}/{(o["rank"]==rk).sum()} ; incumbent won {q.won.mean():.3f} ; mean px open+24h {q.px_open24h.mean():.3f} (n={q.px_open24h.notna().sum()}) ; mean px Fri-after-tracking {q.px_fri_after.mean():.3f}')
    for c in ['px_open24h','px_fri_after']:
        for lo,hi in [(0,0.2),(0.2,0.8),(0.8,1.01)]:
            z=q[(q[c]>=lo)&(q[c]<hi)]; print(f'   {c} in [{lo},{hi}): n={len(z)} mean_px={z[c].mean():.3f} win_rate={z.won.mean():.3f}')
print(o[(o.listed)&(o.won==0)].round(3).to_string())
