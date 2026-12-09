"""Prep: enrich top10 fills + full tape with market outcomes, timing, taker flag heuristics, post-trade prices.
Outputs strategy/data_ext/top10_enriched.parquet, tape_enriched.parquet, event_ref.csv"""
import pandas as pd, numpy as np
D='polymarket-history/data/'; O='strategy/data_ext/'
m=pd.read_csv(D+'markets.csv',parse_dates=['open_time_utc','close_time_utc'])
t=pd.read_csv(D+'top10_trades.csv').drop_duplicates()
a=pd.read_parquet(O+'tape_all.parquet')
P=pd.concat([pd.read_csv(D+f'prices_{f}.csv',usecols=['ts','market_id','yes_price']) for f in ['spotify_global','spotify_us','billboard_hot100']])
P=P.sort_values(['ts','market_id']).reset_index(drop=True)
print('price rows',len(P),'markets with prices',P.market_id.nunique())

# ---- event reference
ev=m.groupby('event_id').agg(family=('family','first'),rank=('rank','first'),week_end_date=('week_end_date','first'),ev_open=('open_time_utc','min'),closed=('closed','min'),n_listed=('market_id','size')).reset_index()
w=m[m.won==1].groupby('event_id').agg(win_close=('close_time_utc','min'),win_market=('market_id','first'),win_label=('label','first'),n_win=('won','size'))
ev=ev.join(w,on='event_id')
ev['ev_res']=ev.win_close.fillna(ev.event_id.map(m.groupby('event_id').close_time_utc.min()))
# decided time: first ts after which winner yes price stays >=0.95
dec={}
for eid,mk in ev.dropna(subset=['win_market']).set_index('event_id').win_market.items():
    p=P[P.market_id==mk]
    if len(p)==0: continue
    below=p[p.yes_price<0.95]
    dec[eid]= p.ts.iloc[0] if len(below)==0 else (p[p.ts>below.ts.iloc[-1]].ts.min() if (p.ts>below.ts.iloc[-1]).any() else np.nan)
ev['t_decided']=ev.event_id.map(dec)
ev['ev_open_ts']=ev.ev_open.astype('datetime64[s]').astype('int64')
ev['ev_res_ts']=ev.ev_res.astype('datetime64[s]').astype('int64').where(ev.ev_res.notna())
ev.to_csv(O+'event_ref.csv',index=False)
print('events',len(ev),'with winner',ev.n_win.notna().sum(),'with t_decided',ev.t_decided.notna().sum())
print('hours decided before resolution (median by family):'); 
ev['dec_lead_h']=(ev.ev_res_ts-ev.t_decided)/3600
print(ev.groupby(['family','rank']).dec_lead_h.describe().round(1))

# ---- taker heuristic on full tape
a['wsz']=a.groupby(['tx','wallet'])['size'].transform('sum'); a['txsz']=a.groupby('tx')['size'].transform('sum')
a['txrows']=a.groupby('tx')['size'].transform('size'); a['wrows']=a.groupby(['tx','wallet'])['size'].transform('size')
half=(a.wsz-a.txsz/2).abs()<=np.maximum(0.011*a.txsz/2,0.02)
a['role']=np.where(a.txrows<=2,'ambig',np.where(half&(a.wrows==1),'taker','maker'))
# sanity: exactly one taker per classifiable tx
chk=a[a.txrows>2].groupby('tx').role.apply(lambda s:(s=='taker').sum()); print('takers per >2row tx',chk.value_counts().to_dict())
bad=chk[chk!=1].index; a.loc[a.tx.isin(bad),'role']='ambig'

def enrich(df,szcol):
    df=df.copy()
    df['pe']=np.where(df.outcome=='Yes',df.price,1-df.price)          # yes-equivalent price
    df['dir']=np.where((df.side=='BUY')==(df.outcome=='Yes'),1,-1)     # +1 = long Yes exposure
    mk=m.set_index('market_id')
    df['won']=df.market_id.map(mk.won); df['mclosed']=df.market_id.map(mk.closed); df['last_yes']=df.market_id.map(mk.last_yes_price)
    df['mvol']=df.market_id.map(mk.volume_shares); df['event_id']=df.market_id.map(mk.event_id)
    term=df.won.where(df.mclosed==1,df.last_yes)                         # resolution value (open mkts: last price)
    df['pnl']=df['dir']*(term-df.pe)*df[szcol]                            # mark-to-resolution PnL of the fill
    e=ev.set_index('event_id')
    for c in ['ev_open_ts','ev_res_ts','t_decided']: df[c]=df.event_id.map(e[c])
    df['h_since_open']=(df.ts-df.ev_open_ts)/3600; df['h_to_res']=(df.ev_res_ts-df.ts)/3600
    df['post_decided']=df.ts>=df.t_decided
    df=df.sort_values('ts').reset_index(drop=True)
    # sampled prices before / after
    Pm=P.rename(columns={'ts':'pts'})
    x=pd.merge_asof(df[['ts','market_id']].assign(i=df.index),Pm.assign(k=Pm.pts),left_on='ts',right_on='k',by='market_id',direction='backward')
    df['p0']=x.yes_price.values; df['p0_age_min']=(df.ts-x.pts.values)/60
    last=P.groupby('market_id').ts.max()
    for h in [1,6,24]:
        q=df[['ts','market_id']].copy(); q['k']=q.ts+h*3600
        q=q.sort_values('k'); x=pd.merge_asof(q.assign(i=q.index),Pm.assign(k2=Pm.pts),left_on='k',right_on='k2',by='market_id',direction='backward').set_index('i')
        ph=x.yes_price.reindex(df.index)
        # if horizon passes end of the price series of a resolved market -> use resolution value
        beyond=(df.ts+h*3600)>df.market_id.map(last)
        ph=ph.where(~(beyond&(df.mclosed==1)),df.won)
        df[f'p{h}']=ph.values
    return df
t2=enrich(t.rename(columns={'transaction_hash':'tx'}),'size_shares')
role=a.groupby(['tx','wallet']).role.first()
t2['role']=pd.MultiIndex.from_frame(t2[['tx','wallet']]).map(role).fillna('not_in_tape')
t2.to_parquet(O+'top10_enriched.parquet',index=False)
a2=enrich(a,'size'); a2.to_parquet(O+'tape_enriched.parquet',index=False)
print(t2.role.value_counts()); print('top10 fills with no sampled price',t2.p0.isna().sum(),' in zero-vol markets',(t2.mvol==0).sum(), t2[t2.mvol==0].username.value_counts().to_dict())
print('p0 age min quantiles',t2.p0_age_min.quantile([.5,.9,.99]).round(1).to_dict())
# completeness: tape shares/2 vs volume_shares
tv=a.groupby('market_id')['size'].sum()/2; c=m.set_index('market_id').volume_shares
cmp=pd.DataFrame({'tape':tv,'gamma':c}).dropna(); cmp=cmp[m.set_index('market_id').closed.reindex(cmp.index)==1]
print('markets compared',len(cmp),'sum tape',cmp.tape.sum().round(0),'sum gamma',cmp.gamma.sum().round(0)); r=(cmp.tape/cmp.gamma.replace(0,np.nan)); print(r.describe().round(3)); print('tape>0 but gamma==0:',((cmp.tape>0)&(cmp.gamma==0)).sum(), 'shares',cmp[cmp.gamma==0].tape.sum())

z=m[m.volume_shares==0]; zp=z[z.market_id.isin(P.market_id)]
print('zero-gamma-vol markets',len(z),'with price series',len(zp),'with tape trades',z.market_id.isin(a.market_id).sum(),'winners among zero-vol',int(z.won.sum()))
print(m[(m.volume_shares==0)&m.market_id.isin(a.market_id)].groupby(['family','rank']).size())
print(m[(m.volume_shares==0)&m.market_id.isin(a.market_id)].week_end_date.agg(['min','max']))
print(ev[['family','rank','ev_open','ev_res','ev_open_ts','ev_res_ts','t_decided']].head(3))
