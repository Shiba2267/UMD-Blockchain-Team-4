from a01_common import *
m=load_markets(); p=load_prices()
print("price rows",len(p),"markets w/ prices",p.market_id.nunique())
print("dup (market,ts):",p.duplicated(['market_id','ts']).sum()," price range",p.yes_price.min(),p.yes_price.max()," nulls",p.isna().sum().sum())
print("ts vs timestamp_utc mismatch:",(pd.to_datetime(p.timestamp_utc)!=pd.to_datetime(p.ts,unit='s')).sum())
print("overall ts range",pd.to_datetime(p.ts.min(),unit='s'),pd.to_datetime(p.ts.max(),unit='s'))
p=p.sort_values(['market_id','ts'])
p['dt']=p.groupby('market_id').ts.diff()
p['chg']=p.groupby('market_id').yes_price.diff().fillna(1).ne(0)
print("tick grid: distinct price*1000 mod 5 !=0 share:",((p.yes_price*1000).round()%5!=0).mean(), " mod10!=0:",((p.yes_price*1000).round()%10!=0).mean())
print("dt quantiles (s):",p.dt.quantile([.01,.5,.9,.99,.999,1]).round(0).to_dict())
print("share of intervals: <=660s",(p.dt<=660).mean()," >1h",(p.dt>3600).mean()," >6h",(p.dt>21600).mean(),"; count>1h",(p.dt>3600).sum(),"count>6h",(p.dt>21600).sum())
# per market stats
def longest_run(ch):
    # ch: boolean change flags; longest run of unchanged
    a=(~ch.values).astype(int); best=cur=0
    for v in a:
        cur=cur+1 if v else 0
        if cur>best: best=cur
    return best
g=p.groupby('market_id')
s=g.agg(n=('ts','size'),first=('ts','min'),last=('ts','max'),maxgap=('dt','max'),nchg=('chg','sum'),pmin=('yes_price','min'),pmax=('yes_price','max'),pfirst=('yes_price','first'),plast=('yes_price','last'))
s['longest_flat_pts']=g.chg.apply(longest_run)
s=s.reset_index().merge(m[['market_id','event_id','family','rank','label','named','is_other','is_slot','traded','volume_shares','won','closed','open','close','last_yes_price']],on='market_id',how='right')
s['has_px']=s.n.notna()
print("has price history by label type / traded:\n",pd.crosstab([s.named,s.traded],s.has_px))
print("no-price but named:\n",s[s.named&~s.has_px].groupby(['family','rank']).size())
print("price but untraded:\n",s[~s.traded&s.has_px][['family','label','n','pmin','pmax','won']].groupby(['family']).agg(n=('label','size'),otherlab=('label',lambda x:(x.str.lower()=='other').sum()),slot=('label',lambda x:x.str.match('^Song').sum())))
s['first_dt']=pd.to_datetime(s['first'],unit='s'); s['last_dt']=pd.to_datetime(s['last'],unit='s')
s['open_lag_h']=(s.first_dt-s.open).dt.total_seconds()/3600
s['close_lag_h']=(s.close-s.last_dt).dt.total_seconds()/3600
s['life_h']=(s.close-s.open).dt.total_seconds()/3600
s['expected_pts']=s.life_h*6; s['fill']=s.n/s.expected_pts
s['flat_share']=1-s.nchg/s.n
s['longest_flat_h']=s.longest_flat_pts/6
x=s[s.has_px&(s.closed==1)]
print("n closed w/px",len(x))
for c in ['open_lag_h','close_lag_h','life_h','fill','flat_share','longest_flat_h','n','nchg']:
    print(c,x[c].describe(percentiles=[.05,.25,.5,.75,.95]).round(2).to_dict())
print("open_lag>24h:",(x.open_lag_h>24).sum(),"; close_lag>24h:",(x.close_lag_h>24).sum(),"; close_lag<0:",(x.close_lag_h<0).sum(), "; first before open:",(x.open_lag_h<0).sum())
print("by family/rank traded only (medians):\n",x[x.traded].groupby(['family','rank'])[['n','life_h','fill','nchg','flat_share','longest_flat_h','open_lag_h','close_lag_h']].median().round(2))
print("last price vs last_yes_price for closed: last px sample dist for winners",x[x.won==1].plast.describe().round(3).to_dict()," losers",x[x.won==0].plast.describe().round(4).to_dict())
print("winners whose last sampled px <0.9:",(x[x.won==1].plast<0.9).sum()," losers last px>0.1:",(x[x.won==0].plast>0.1).sum())
print("nchg distribution for traded markets:",x[x.traded].nchg.quantile([.1,.25,.5,.75,.9]).to_dict(), " markets with <10 price changes:",(x[x.traded].nchg<10).mean())
s.to_csv(T+r"\market_price_quality.csv",index=False)
# March zero-volume events: do they have prices?
z=s[s.event_id.isin(s.groupby('event_id').volume_shares.sum().loc[lambda v:v==0].index)]
print("zero-vol events price coverage:\n",z.groupby('event_id').agg(fam=('family','first'),n=('market_id','size'),haspx=('has_px','sum'),pts=('n','sum'),nchg=('nchg','sum')))
