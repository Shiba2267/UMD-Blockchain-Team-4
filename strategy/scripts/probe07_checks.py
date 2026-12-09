import pandas as pd, os, re, unicodedata, sys
sys.path.insert(0, os.path.dirname(__file__))
PD=os.path.join(os.path.dirname(__file__),'..','data_ext','probe_spotify')
# rebuild all source rows quickly by re-importing logic: read truth script output is only best; so recompute conflicts here
import glob
from probe07_kworb_parse import parse_kworb_chart,_num
rows=[]
for region,page in (('Global','global_weekly'),('US','us_weekly')):
    for f in sorted(glob.glob(os.path.join(PD,'wb',page,'*.html')))+[os.path.join(PD,f'kworb_{page}.html')]:
        meta,df=parse_kworb_chart(f); wk=meta['chart_date']
        df['pos']=df.Pos.astype(int); df['streams']=df.Streams.map(_num); df['delta']=df['Streams+'].map(_num)
        for _,r in df[df.pos<=2].iterrows(): rows.append((region,wk,r.pos,r.track_id,r.streams,'weekly_page'))
        prev=df[df.delta.notna()].copy(); prev['ps']=prev.streams-prev.delta; prev=prev.sort_values('ps',ascending=False).head(2)
        pw=(pd.Timestamp(wk)-pd.Timedelta(days=7)).strftime('%Y-%m-%d')
        for k,(_,r) in enumerate(prev.iterrows(),1): rows.append((region,pw,k,r.track_id,r.ps,'derived'))
tw=pd.read_csv(os.path.join(PD,'parsed_tracks_weekly_long.csv')); tw=tw[tw.pos<=2]
for _,r in tw.iterrows(): rows.append((r.country,r.date,r.pos,r.track_id,r.streams,'track_page'))
T=pd.DataFrame(rows,columns=['region','week','pos','track_id','streams','src']).drop_duplicates()
T=T[T.week>='2025-11-01']
P=T.pivot_table(index=['region','week','pos'],columns='src',values='track_id',aggfunc='first')
S=T.pivot_table(index=['region','week','pos'],columns='src',values='streams',aggfunc='first')
for a,b in (('weekly_page','track_page'),('weekly_page','derived'),('track_page','derived')):
    x=P[[a,b]].dropna(); y=S[[a,b]].dropna()
    print(f'{a} vs {b}: cells both={len(x)} same track={(x[a]==x[b]).sum()} | streams equal={(y[a]==y[b]).sum()}/{len(y)}')
# weekly_page captures: distinct chart weeks by region
print(T[T.src=='weekly_page'].groupby('region').week.nunique().to_dict())
# "Other" resolutions: was the kworb winner listed in that Polymarket event?
m=pd.read_csv(os.path.join(PD,'..','..','..','polymarket-history','data','markets.csv'))
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+',' ',re.sub(r'\(.*?\)|\[.*?\]',' ',s)).strip()
v=pd.read_csv(os.path.join(PD,'validate_weekly_vs_polymarket.csv'))
o=m[(m.won==1)&(m.song=='Other')&m.family.str.startswith('spotify')]
for _,r in o.iterrows():
    ev=m[m.event_id==r.event_id]
    d=pd.Timestamp(r.close_time_utc).normalize()-pd.Timedelta(days=1)
    while d.day_of_week!=3: d-=pd.Timedelta(days=1)
    k=v[(v.family==r.family)&(v['rank']==r['rank'])&(v.week==d.strftime('%Y-%m-%d'))].kworb.iloc[0]
    title=norm(k.split(' - ',1)[1])
    listed=[s for s in ev.song if norm(s)==title or norm(s) in title]
    print(r.family,r.event_title,'| kworb #1:',k.encode('ascii','ignore').decode(),'| listed in event as:',[x for x in listed if x!='Other'],'| n outcomes',len(ev))
