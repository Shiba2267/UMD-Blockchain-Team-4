"""Build song-day panel: Spotify streams + YouTube views (real days only), two matching variants.
Output: strategy/data_ext/05_panel.parquet"""
import pandas as pd, numpy as np, re, unicodedata, sys
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
R=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"
yt=pd.read_csv(R+r"\YoutubeSpotify-data\youtube_daily.csv",parse_dates=['date'])
sp=pd.read_csv(R+r"\YoutubeSpotify-data\spotify_daily.csv",parse_dates=['date'])
sp['song']=sp.artist+' || '+sp.title
id2song=sp.drop_duplicates('track_id').set_index('track_id').song
# check yt artist/title agree with sp for the id
chk=yt.dropna(subset=['spotify_track_id']).drop_duplicates('video_id')
print('yt (artist,title) == sp (artist,title) for its track id:',((chk.spotify_artist+' || '+chk.spotify_title)==chk.spotify_track_id.map(id2song)).mean())
yt['songA']=yt.spotify_track_id.map(id2song)
# ---- augmented matching
def nrm(s):
    s=unicodedata.normalize('NFKD',str(s)).lower(); return ' '.join(re.sub(r'[^a-z0-9 ]',' ',s).split())
def base_title(t): return re.sub(r'\(.*?\)|\[.*?\]| - .*$','',t)
songs=sp.groupby('song').agg(artist=('artist','first'),title=('title','first'),featured=('featured','first'),first=('date','min'),last=('date','max'),peak=('rank','min'),cont=('polymarket_contender','max')).reset_index()
songs['nt']=songs.title.map(lambda t:nrm(base_title(t)))
uniq_title=songs.groupby('nt').song.transform('nunique')==1
um=yt[yt.songA.isna()].drop_duplicates('video_id')[['video_id','video_title']].copy(); um['nv']=um.video_title.map(nrm); um['tk']=um.nv.str.split().map(set)
aug={}
amb=0
for _,s in songs[uniq_title & (songs.nt.str.len()>=5)].iterrows():
    tt=set(s.nt.split()); ar=set(nrm(s.artist).split())
    feats=[set(nrm(f).split()) for f in str(s.featured).split(',')] if isinstance(s.featured,str) else []
    for _,v in um.iterrows():
        ok = (v.nv==s.nt) or (tt<=v.tk and ((ar and ar<=v.tk) or any(f and f<=v.tk for f in feats)))
        if ok:
            if v.video_id in aug and aug[v.video_id]!=s.song: aug[v.video_id]=None; amb+=1
            elif v.video_id not in aug: aug[v.video_id]=s.song
aug={k:v for k,v in aug.items() if v}
# documented manual override: the HUNTR/X Golden lyric video carries no artist token (uploader = Sony Animation)
for _,v in um.iterrows():
    if 'golden' in v.tk and {'kpop','demon','hunters'}<=v.tk and 'HUNTR/X || Golden' in set(songs.song): aug[v.video_id]='HUNTR/X || Golden'
print('augmented video->song additions:',len(aug),'ambiguous dropped:',amb)
yt['songB']=yt.songA.fillna(yt.video_id.map(aug))
# window constraint for augmented rows: within song's Spotify presence +-14d
w=songs.set_index('song')
isaug=yt.songA.isna()&yt.songB.notna()
f=yt.songB.map(w['first']); l=yt.songB.map(w['last'])
bad=isaug&((yt.date<f-pd.Timedelta(days=14))|(yt.date>l+pd.Timedelta(days=14)))
print('aug rows:',isaug.sum(),'outside song window (dropped):',bad.sum())
yt.loc[bad,'songB']=np.nan
a=yt[yt.songA.isna()&yt.songB.notna()].groupby(['songB','video_title']).agg(days=('date','size'),views=('views_24h','sum')).reset_index().sort_values('views',ascending=False)
a['cont']=a.songB.map(w.cont)
a.to_csv(R+r"\strategy\data_ext\05_yt_augmented_matches.csv",index=False)
pd.set_option('display.width',220); pd.set_option('display.max_colwidth',70)
print(a[a.cont].head(40).to_string())
print('aug videos for contenders:',a[a.cont].shape[0],'non-contenders:',a[~a.cont].shape[0])
# ---- YouTube song-day: level and same-video-set log change (real consecutive days only)
real=yt[~yt.estimated].copy()
real['snap']=pd.to_datetime(real.as_of_eastern)
real=real.sort_values(['video_id','date'])
real['pv']=real.groupby('video_id').views_24h.shift(1); real['pdate']=real.groupby('video_id').date.shift(1); real['psnap']=real.groupby('video_id').snap.shift(1)
real['consec']=(real.date-real.pdate).dt.days==1
real['gap_h']=(real.snap-real.psnap).dt.total_seconds()/3600
# date-level common YT factor: median log change over ALL videos (removes snapshot-window jitter + weekday)
real['dlv']=np.where(real.consec,np.log(real.views_24h/real.pv),np.nan)
ytfac=real.groupby('date').dlv.median().rename('yt_date_med')
out=[]
for var in ['songA','songB']:
    r=real.dropna(subset=[var])
    lvl=r.groupby([var,'date']).agg(yv=('views_24h','sum'),nvid=('video_id','size'),gap_h=('gap_h','first'),snap=('snap','first')).reset_index()
    c=r[r.consec].groupby([var,'date']).agg(cur=('views_24h','sum'),prev=('pv','sum')).reset_index()
    c['dy']=np.log(c.cur/c.prev)
    lvl=lvl.merge(c[[var,'date','dy']],on=[var,'date'],how='left').rename(columns={var:'song'})
    lvl['dy_adj']=lvl.dy-lvl.date.map(ytfac)
    lvl['variant']=var[-1]; out.append(lvl)
ytp=pd.concat(out)
# ---- Spotify song-day
s=sp.groupby(['song','date']).agg(streams=('streams','sum'),rank=('rank','min'),cont=('polymarket_contender','max'),nid=('track_id','nunique')).reset_index()
contsongs=set(s[s.cont].song); s['cont']=s.song.isin(contsongs)
s=s.sort_values(['song','date']); s['pS']=s.groupby('song').streams.shift(1); s['pD']=s.groupby('song').date.shift(1)
s['ds']=np.where((s.date-s.pD).dt.days==1,np.log(s.streams/s.pS),np.nan)
s['ds_adj']=s.ds-s.groupby('date').ds.transform('median')
s['first']=s.groupby('song').date.transform('min'); s['age']=(s.date-s['first']).dt.days
s['peak']=s.groupby('song')['rank'].transform('min')
print('spotify song-days',len(s),'songs',s.song.nunique(),'contender songs',len(contsongs),'days with nid>1',(s.nid>1).sum())
for var in ['A','B']:
    p=s.merge(ytp[ytp.variant==var].drop(columns='variant'),on=['song','date'],how='left')
    p.to_parquet(R+rf"\strategy\data_ext\05_panel_{var}.parquet")
    c=p[p.cont]
    print(f'variant {var}: song-days with YT level {p.yv.notna().sum()} ({p.yv.notna().mean():.3f}); with dy {p.dy.notna().sum()}; songs with any YT {p[p.yv.notna()].song.nunique()}; contenders with any YT {c[c.yv.notna()].song.nunique()}/{c.song.nunique()}; contender song-days with dy {c.dy.notna().sum()}; rank1 days with YT level {p[(p["rank"]==1)].yv.notna().mean():.3f}')
ytfac.to_csv(R+r"\strategy\data_ext\05_yt_date_factor.csv")
