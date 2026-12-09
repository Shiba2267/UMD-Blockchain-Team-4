import pandas as pd, numpy as np, re, unicodedata
pd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_colwidth',70); pd.set_option('display.max_rows',300)
R=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"
yt=pd.read_csv(R+r"\YoutubeSpotify-data\youtube_daily.csv")
sp=pd.read_csv(R+r"\YoutubeSpotify-data\spotify_daily.csv")
mk=pd.read_csv(R+r"\polymarket-history\data\markets.csv")
real=yt[~yt.estimated].copy()
real['snap']=pd.to_datetime(real.as_of_eastern); real['d']=pd.to_datetime(real.date)
day=real.groupby('d').snap.first().reset_index()
# offset in hours from end of date (midnight ET following date)
day['off_h']=(day.snap-(day.d+pd.Timedelta(days=1))).dt.total_seconds()/3600
print('== as_of offset from end-of-day midnight ET (hours)'); print(day.off_h.describe(percentiles=[.05,.25,.5,.75,.95]))
print('asof date == date:',(day.snap.dt.normalize()==day.d).mean(), ' asof date = date+1:',(day.snap.dt.normalize()==day.d+pd.Timedelta(days=1)).mean(), 'other', ((day.snap.dt.normalize()!=day.d)&(day.snap.dt.normalize()!=day.d+pd.Timedelta(days=1))).sum())
print('hour-of-day hist'); print(day.snap.dt.hour.value_counts().sort_index().to_dict())
print('|off|<=2h',(day.off_h.abs()<=2).mean(),'<=6h',(day.off_h.abs()<=6).mean(),'>12h',(day.off_h.abs()>12).sum())
day['gap_h']=day.snap.diff().dt.total_seconds()/3600
print('gap between consecutive real snapshots (h)'); print(day.gap_h.describe(percentiles=[.05,.25,.5,.75,.95]))
cons=day[day.d.diff().dt.days==1]
print('consecutive-calendar-day pairs',len(cons)); print(cons.gap_h.describe(percentiles=[.05,.25,.5,.75,.95]))
print('consecutive pairs with gap<18h (windows overlap >6h):',(cons.gap_h<18).sum(),' gap>30h (>6h unobserved):',(cons.gap_h>30).sum())
print(day.sort_values('off_h').head(8)); print(day.sort_values('off_h').tail(8))
# estimated rows: check interpolation
print('== est rows likes null', yt[yt.estimated].likes_24h.isna().mean(), 'real likes null', real.likes_24h.isna().mean())
# videos per est day present in neighbours?
# matching
m=yt[yt.spotify_title.notna()]
print('== matched share rows',len(m)/len(yt),'real',real.spotify_title.notna().mean())
print('distinct videos',yt.video_id.nunique(),'matched videos',m.video_id.nunique(),'matched tracks',m.spotify_track_id.nunique(), 'matched (artist,title)',m.groupby(['spotify_artist','spotify_title']).ngroups)
# video -> multiple tracks?
print('videos mapping to >1 track', (m.groupby('video_id').spotify_track_id.nunique()>1).sum())
print('videos inconsistently matched (some rows matched, some not)', (yt.groupby('video_id').spotify_title.apply(lambda s:s.notna().nunique())>1).sum())
print('track ids not in spotify file', (~m.spotify_track_id.drop_duplicates().isin(sp.track_id)).sum())
# title->multiple track ids
print('title groups w/ >1 track id', (m.groupby('spotify_title').spotify_track_id.nunique()>1).sum())
print(m.groupby('spotify_title').filter(lambda g:g.spotify_track_id.nunique()>1)[['spotify_artist','spotify_title','spotify_track_id']].drop_duplicates().sort_values('spotify_title').to_string())
vpt=m.groupby('spotify_track_id').video_id.nunique()
print('videos per track dist',vpt.value_counts().sort_index().to_dict())
# contender flag consistency
spc=sp.groupby('track_id').polymarket_contender.max()
mm=m.drop_duplicates('video_id').merge(spc.rename('sp_cont'),left_on='spotify_track_id',right_index=True,how='left')
print('contender flag yt vs sp crosstab'); print(pd.crosstab(mm.polymarket_contender,mm.sp_cont,dropna=False))
print('unmatched rows flagged contender', (yt.spotify_title.isna()&yt.polymarket_contender).sum())
# suspicious matches: normalised token overlap
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).lower()
    s=re.sub(r'[^a-z0-9 ]',' ',s); return set(s.split())
v=m.groupby('video_id').agg(video_title=('video_title','first'),artist=('spotify_artist','first'),title=('spotify_title','first'),tid=('spotify_track_id','first'),days=('date','size'),views=('views_24h','sum'),cont=('polymarket_contender','max')).reset_index()
def chk(r):
    vt=norm(r.video_title); t=norm(re.sub(r'\(.*?\)|\[.*?\]| - .*$','',r.title)); a=norm(r.artist)
    return pd.Series({'title_in':len(t)>0 and t<=vt,'artist_in':len(a)>0 and a<=vt,'t_overlap':len(t&vt)/max(1,len(t)),'a_overlap':len(a&vt)/max(1,len(a))})
v=pd.concat([v,v.apply(chk,axis=1)],axis=1)
print('matched videos',len(v),'title fully in video title',v.title_in.mean(),'artist fully in',v.artist_in.mean(),'both',(v.title_in&v.artist_in).mean())
kw=r'remix|live|cover|karaoke|sped|slowed|reaction|dance practice|performance|teaser|trailer|behind|making|fancam|stage|concert|tiny desk|super bowl|halftime|mashup|medley|version|ver\.|instrumental|8d|nightcore|interview|shorts|vlog|episode|choreography|relay'
v['kw']=v.video_title.str.lower().str.extract('('+kw+')')[0]
print('keyword-flag counts'); print(v.kw.value_counts().to_dict())
sus=v[(~v.artist_in)|(~v.title_in)].sort_values('views',ascending=False)
print('== suspicious (artist or title tokens not all in video title):',len(sus), 'row share of matched', sus.days.sum()/v.days.sum())
print(sus[['video_title','artist','title','days','views','cont','title_in','artist_in']].head(80).to_string())
v.to_csv(R+r"\strategy\data_ext\05_yt_video_match_audit.csv",index=False)
print('== keyword flagged'); print(v[v.kw.notna()].sort_values('views',ascending=False)[['video_title','artist','title','days','cont','kw']].head(60).to_string())
