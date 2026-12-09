import warnings; warnings.filterwarnings('ignore')
from a01_common import *
m=load_markets(); p=load_prices()
R=pd.read_csv(T+r"\event_classified.csv",parse_dates=['tdate','t_res'])
def path(eid,fr='12h',tail=None):
    mm=m[m.event_id==eid]; x=p[p.market_id.isin(mm.market_id)].merge(mm[['market_id','label','won']],on='market_id')
    x['t']=pd.to_datetime(x.ts,unit='s').dt.floor(fr); pv=x.groupby(['t','label']).yes_price.last().unstack().round(3)
    keep=pv.max().sort_values(ascending=False).index[:4]; pv=pv[keep].rename(columns=lambda c:c[:22])
    print(mm.event_title.iloc[0],"| winner:",mm[mm.won==1].label.tolist(),"| winner close",mm[mm.won==1].close.tolist()); print((pv.tail(tail) if tail else pv).to_string())
for f,d,fr,tl in [('spotify_us','2026-05-01','2h',9),('spotify_us','2026-10-16','12h',None),('spotify_us','2026-06-12','2h',8),('spotify_global','2025-12-26','2h',8)]:
    path(R[(R.family==f)&(R.tdate==pd.Timestamp(d))&(R['rank']==1)].event_id.iloc[0],fr,tl)
