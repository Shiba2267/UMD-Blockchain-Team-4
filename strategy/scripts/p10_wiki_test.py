"""Does Wikipedia pageview data lead Spotify streams for Polymarket contender songs?"""
import pandas as pd, numpy as np, re, warnings
import statsmodels.formula.api as smf
from scipy.stats import spearmanr
warnings.filterwarnings('ignore')
pd.set_option('display.width',250)
D=r"strategy/data_ext/probe_leading"
def norm(x): return re.sub(r'[^a-z0-9]','',str(x).lower())
pv=pd.read_csv(D+'/wiki_pageviews_contenders.csv',dtype={'date':str}); pv['date']=pd.to_datetime(pv.date)
s=pd.read_csv(r"YoutubeSpotify-data/spotify_daily.csv",parse_dates=['date'])
s['nt']=s.title.map(norm); s['na']=s.artist.map(norm)
sp=pv[pv.kind=='song'].copy(); sp['nt']=sp.key.str.split('|').str[0].map(norm); sp['na']=sp.key.str.split('|').str[1].str.split(',').str[0].str.split('&').str[0].str.replace(r'(?i)\s+feat.*','',regex=True).map(norm)
print('song articles with pageviews:',sp.key.nunique(),'| distinct wiki titles',sp.wiki_title.nunique())
# dedupe keys mapping to the same wiki title
sp=sp.sort_values('key').drop_duplicates(['wiki_title','date'])
st=s.groupby(['nt','na','date']).streams.sum().reset_index()
j=sp.merge(st,on=['nt','na','date'],how='inner')
print('matched song-days:',len(j),'songs:',j.wiki_title.nunique())
j=j.sort_values(['wiki_title','date'])
g=j.groupby('wiki_title')
j['ls']=np.log(j.streams); j['lp']=np.log(j.views.clip(lower=1))
j['gap']=g.date.diff().dt.days
j['dls']=g.ls.diff(); j['dlp']=g.lp.diff()
j.loc[j.gap!=1,['dls','dlp']]=np.nan
j['dls_f1']=g.dls.shift(-1); j['gap_f1']=g.gap.shift(-1); j.loc[j.gap_f1!=1,'dls_f1']=np.nan
j['dlp_l1']=g.dlp.shift(1)
j['dow']=j.date.dt.dayofweek
# cross-section level correlation
cs=j.groupby('date').apply(lambda x: spearmanr(x.views,x.streams)[0] if len(x)>=8 else np.nan).dropna()
print('daily cross-sectional Spearman(pageviews, streams): median %.3f  IQR [%.3f, %.3f]  n_days %d'%(cs.median(),cs.quantile(.25),cs.quantile(.75),len(cs)))
d=j.dropna(subset=['dls_f1','dls','dlp'])
print('regression rows',len(d),'songs',d.wiki_title.nunique())
m0=smf.ols('dls_f1 ~ dls + C(dow)',d).fit(cov_type='cluster',cov_kwds={'groups':d.wiki_title})
m1=smf.ols('dls_f1 ~ dls + dlp + C(dow)',d).fit(cov_type='cluster',cov_kwds={'groups':d.wiki_title})
print('next-day stream change ~ today stream change (+dow): R2=%.4f'%m0.rsquared)
print(' + today pageview change: R2=%.4f  beta_dlp=%.4f  t=%.2f  p=%.4f'%(m1.rsquared,m1.params['dlp'],m1.tvalues['dlp'],m1.pvalues['dlp']))
# reverse direction (do streams lead pageviews?)
j['dlp_f1']=g.dlp.shift(-1); j.loc[j.gap_f1!=1,'dlp_f1']=np.nan
d2=j.dropna(subset=['dlp_f1','dls','dlp'])
m2=smf.ols('dlp_f1 ~ dlp + dls + C(dow)',d2).fit(cov_type='cluster',cov_kwds={'groups':d2.wiki_title})
print('reverse: next-day pageview change ~ today stream change: beta_dls=%.4f t=%.2f'%(m2.params['dls'],m2.tvalues['dls']))
print('contemporaneous corr(dls,dlp)=%.3f'%d[['dls','dlp']].corr().iloc[0,1])
# weekly horizon: next-7d streams vs past-7d, with pageview momentum
rows=[]
for k,x in j.groupby('wiki_title'):
    x=x.set_index('date').asfreq('D')
    s7=x.streams.rolling(7,min_periods=7).sum(); p3=x.views.rolling(3,min_periods=3).mean(); p7=x.views.shift(3).rolling(7,min_periods=7).mean()
    sm=np.log(x.streams.rolling(3,min_periods=3).mean()/x.streams.shift(3).rolling(7,min_periods=7).mean())
    y=np.log(s7.shift(-7)/s7)
    t=pd.DataFrame({'y':y,'pm':np.log(p3/p7),'sm':sm,'k':k}).dropna(); t=t[t.index.dayofweek==3]  # evaluate each Thursday
    rows.append(t)
W=pd.concat(rows)
if len(W)>50:
    a=smf.ols('y ~ sm',W).fit(cov_type='cluster',cov_kwds={'groups':W.k}); b=smf.ols('y ~ sm + pm',W).fit(cov_type='cluster',cov_kwds={'groups':W.k})
    print('weekly (Thursdays) next-week/this-week log stream ratio: n=%d songs=%d | R2 stream-momentum only=%.4f | + pageview momentum R2=%.4f beta=%.4f t=%.2f p=%.4f'%(len(W),W.k.nunique(),a.rsquared,b.rsquared,b.params['pm'],b.tvalues['pm'],b.pvalues['pm']))
# Pre-release: Friday debuts -> artist pageviews before release vs day-1 streams
first=s.groupby('track_id').date.min().rename('first_date')
fd=s.merge(first,on='track_id'); fd=fd[(fd.date==fd.first_date)&(fd.first_date>'2025-10-10')&(fd.date.dt.dayofweek==4)&(fd['rank']<=50)]
best=fd.sort_values('streams',ascending=False).drop_duplicates(['na','date'])  # artist's biggest debut that Friday
ap=pv[pv.kind=='artist'].copy(); ap['na']=ap.key.map(norm)
res=[]
for _,r in best.iterrows():
    a=ap[ap.na==r.na].set_index('date').views
    if len(a)==0: continue
    pre=a[(a.index>=r.date-pd.Timedelta(days=4))&(a.index<=r.date-pd.Timedelta(days=1))].mean()   # Mon-Thu before release
    base=a[(a.index>=r.date-pd.Timedelta(days=35))&(a.index<=r.date-pd.Timedelta(days=8))].mean()
    res.append((r.date.date(),r.artist,r.title,r['rank'],r.streams,pre,base,pre/base if base else np.nan))
P=pd.DataFrame(res,columns=['date','artist','title','d1_rank','d1_streams','artist_pv_pre4d','artist_pv_base','pv_ratio']).dropna()
print('\nFriday top-50 debuts whose artist has pageview series: n=',len(P))
if len(P)>=8:
    print('Spearman(artist pageviews Mon-Thu pre-release, day-1 streams)= %.3f p=%.4f'%spearmanr(P.artist_pv_pre4d,P.d1_streams))
    print('Spearman(artist baseline pageviews d-35..d-8, day-1 streams)= %.3f p=%.4f'%spearmanr(P.artist_pv_base,P.d1_streams))
    print('Spearman(pre/base ratio, day-1 streams)= %.3f p=%.4f'%spearmanr(P.pv_ratio,P.d1_streams))
    print(P.sort_values('d1_streams',ascending=False).head(25).round(2).to_string().encode('ascii','replace').decode())
P.to_csv(D+'/wiki_prerelease_vs_debut.csv',index=False)
# article-existence lag: first pageview date vs first spotify date
fs=st.groupby(['nt','na']).date.min().rename('first_spot').reset_index()
fp=sp[sp.views>0].groupby(['wiki_title','nt','na']).date.min().rename('first_pv').reset_index().merge(fs,on=['nt','na'])
fp['lag']=(fp.first_pv-fp.first_spot).dt.days
new=fp[fp.first_spot>'2025-10-10']
print('\nsongs first charting after 2025-10-10: n=%d ; wiki article first pageview minus first Spotify chart day: median %s d ; share with article live >=1 day BEFORE first chart day: %.2f'%(len(new),new.lag.median(),(new.lag<0).mean()))
