import warnings; warnings.filterwarnings('ignore')
from a01_common import *
import unicodedata
m=load_markets(); p=load_prices(); S=pd.read_parquet(DER+r"\event_sums.parquet")
R=pd.read_csv(T+r"\event_classified.csv",parse_dates=['t_open','t_res','trk_start','trk_end','tdate'])
# --- empty-book artifact: first sampled price per market
f=p.sort_values('ts').groupby('market_id').yes_price.first()
print("first sampled price: share in [0.45,0.55]:",((f>=.45)&(f<=.55)).mean().round(3)," exactly .5:",(f==.5).mean().round(3)," quantiles",f.quantile([.1,.25,.5,.75,.9]).to_dict())
# time for event sum to first fall within [0.9,1.1] and stay 1h
out=[]
for eid,g in S.groupby('event_id'):
    g=g.sort_values('t'); ok=((g['sum']>=.9)&(g['sum']<=1.1)).rolling(6).sum()==6
    out.append((eid,g.h_from_open[ok].min() if ok.any() else np.nan))
st=pd.DataFrame(out,columns=['event_id','h_settle']).merge(R[['event_id','family']],on='event_id',how='left')
print("hours from first price until event sum settles in [0.9,1.1] for 1h:",st.h_settle.describe(percentiles=[.1,.25,.5,.75,.9]).round(1).to_dict()); print(st.groupby('family').h_settle.median())
# --- sum after settling
Z=S[(S.h_from_open>24)&((S.h_to_res>1)|S.h_to_res.isna())]
print("SUM (>24h after open, >1h before res): n",len(Z),Z['sum'].describe(percentiles=[.01,.05,.25,.5,.75,.95,.99]).round(3).to_dict())
print(" share >1.00",(Z['sum']>1).mean().round(3),">1.02",(Z['sum']>1.02).mean().round(3),">1.05",(Z['sum']>1.05).mean().round(3),">1.10",(Z['sum']>1.1).mean().round(3),"<0.98",(Z['sum']<.98).mean().round(3),"<0.95",(Z['sum']<.95).mean().round(3),"<0.90",(Z['sum']<.9).mean().round(3))
print(Z.groupby(['family','rank'])['sum'].describe(percentiles=[.05,.5,.95]).round(3)[['5%','50%','95%','mean']])
Z2=Z.merge(R[['event_id','win_priced','n_late']],on='event_id')
print("median/5% sum by winner-listed flag:",Z2.groupby('win_priced')['sum'].describe(percentiles=[.05,.5,.95]).round(3)[['5%','50%','95%']].to_dict('index'))
print("sum vs top price (uncertainty): by top-price bucket"); Z['tb']=pd.cut(Z.top,[0,.5,.8,.95,.99,1]); print(Z.groupby('tb',observed=True)['sum'].describe(percentiles=[.05,.5,.95]).round(3)[['count','5%','50%','95%']])
Z['q']=pd.PeriodIndex(Z.t,freq='Q').astype(str); print("median sum by quarter:",Z.groupby('q')['sum'].median().round(3).to_dict(), " 95%:",Z.groupby('q')['sum'].quantile(.95).round(3).to_dict())
# --- late-added markets
pf=p.groupby('market_id').ts.min().rename('first_ts'); mm=m.merge(pf,on='market_id').merge(R[['event_id','t_open','t_res','trk_start']],on='event_id')
mm['late_h']=(pd.to_datetime(mm.first_ts,unit='s')-mm.t_open).dt.total_seconds()/3600
late=mm[mm.late_h>6]; print("late-added markets:",len(late)," of which won:",int(late.won.sum())," late_h quantiles:",late.late_h.quantile([.25,.5,.75,1]).round(1).to_dict())
print(late[['family','rank','event_title','label','late_h','won','volume_shares']].assign(event_title=late.event_title.str[-28:]).round(1).to_string(index=False))
print("market open_time vs event first open (h) for late ones — does markets.csv open_time reveal lateness? corr check:",((late.open-late.t_open).dt.total_seconds()/3600).round(1).tolist()[:12])
# --- labels
raw=open(D+r"\markets.csv",'rb').read(); print("U+FFFD bytes in markets.csv:",raw.count(b'\xef\xbf\xbd')," non-ascii labels:",m.label.str.contains(r'[^\x00-\x7f]').sum())
print(m[m.label.str.contains('�')].label.unique()[:10])
nm=m[m.named].copy()
print("separator used:", {'en-dash':nm.label.str.contains(' – ').sum(),'hyphen':nm.label.str.contains(' - ').sum(),'by':nm.label.str.contains(' by ').sum(),'none':(~nm.label.str.contains(' – | - | by ')).sum()})
print("artist blank among named:",nm.artist.isna().sum(), "; labels with >1 ' - ':",(nm.label.str.count(' - ')>1).sum(), nm[nm.label.str.count(' - ')>1].label.unique()[:8])
print("labels with both ' - ' and ' by ':",nm[nm.label.str.contains(' - ')&nm.label.str.contains(' by ')].label.unique()[:8])
print("no-separator labels:",nm[~nm.label.str.contains(' – | - | by ')].label.unique()[:20])
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
    s=re.sub(r"\(.*?\)|\[.*?\]",'',s); s=re.sub(r"[^a-z0-9 ]",'',s.replace('&','and')); return re.sub(r'\s+',' ',s).strip()
def norm_artist(a):
    a=str(a); a=re.split(r",|&| ft\.? | feat\.? | with | x |:|/(?!X)",a,flags=re.I)[0]; return norm(a)
nm['song_n']=nm.song.map(norm); nm['artist_n']=nm.artist.map(norm_artist); nm['key']=nm.song_n+'|'+nm.artist_n
print("distinct: raw labels",nm.label.nunique()," raw (song,artist)",nm.drop_duplicates(['song','artist']).shape[0]," normalized song|primary-artist",nm.key.nunique()," normalized song title only",nm.song_n.nunique()," primary artists",nm.artist_n.nunique())
v=nm.groupby('key').label.nunique(); print("keys with >1 raw label variant:",(v>1).sum()); 
ex=nm[nm.key.isin(v[v>1].index)].groupby('key').label.unique().head(12); [print("  ",k,'->',list(x)) for k,x in ex.items()]
sv=nm.groupby('song_n').artist_n.nunique(); print("song titles mapping to >1 normalized artist (collisions or split errors):",(sv>1).sum()); [print("  ",k,list(nm[nm.song_n==k].label.unique())[:5]) for k in sv[sv>1].index[:15]]
k=nm.groupby('key').agg(n_markets=('market_id','size'),n_events=('event_id','nunique'),fams=('family','nunique'),wins=('won','sum'),shares=('volume_shares','sum'),label=('label','first')).sort_values('n_markets',ascending=False)
k.to_csv(T+r"\songs_normalized.csv"); print("songs appearing in 1 event only:",(k.n_events==1).sum()," in >=10 events:",(k.n_events>=10).sum()," distinct winning songs:",(k.wins>0).sum())
print(k.head(12).to_string())
w=nm[nm.won==1].groupby(['family','rank']).key.nunique(); print("distinct winners per family/rank:",w.to_dict())
print("named markets per event: ",nm.groupby('event_id').size().describe().round(1).to_dict())
