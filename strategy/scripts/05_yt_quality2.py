import pandas as pd, numpy as np, re, unicodedata, sys
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
pd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_colwidth',75); pd.set_option('display.max_rows',400)
R=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"
yt=pd.read_csv(R+r"\YoutubeSpotify-data\youtube_daily.csv")
sp=pd.read_csv(R+r"\YoutubeSpotify-data\spotify_daily.csv")
mk=pd.read_csv(R+r"\polymarket-history\data\markets.csv")
v=pd.read_csv(R+r"\strategy\data_ext\05_yt_video_match_audit.csv")
print('== keyword flagged'); print(v[v.kw.notna()].sort_values('views',ascending=False)[['video_title','artist','title','days','cont','kw']].to_string())
print('mojibake rows (U+FFFD in title):', yt.video_title.str.contains('\ufffd').sum(), yt.video_title.str.contains('\ufffd').mean())
# contender flag mismatches
spc=sp.groupby('track_id').agg(sp_cont=('polymarket_contender','max'),artist=('artist','first'),title=('title','first'),peak=('rank','min'),days=('date','size'),maxs=('streams','max'))
m=yt[yt.spotify_title.notna()]
mv=m.drop_duplicates('video_id').merge(spc[['sp_cont']],left_on='spotify_track_id',right_index=True)
print('== flag mismatches'); print(mv[mv.polymarket_contender!=mv.sp_cont][['video_title','spotify_artist','spotify_title','polymarket_contender','sp_cont']].to_string())
# contenders (spotify file flag) with no YT rows
cont=spc[spc.sp_cont].copy()
ytdays=m.groupby('spotify_track_id').agg(yt_days=('date','nunique'),yt_real_days=('estimated',lambda s:(~s).sum()),nvid=('video_id','nunique'),yt_first=('date','min'),yt_last=('date','max'))
realdays=m[~m.estimated].groupby('spotify_track_id').date.nunique().rename('yt_real_d')
cont=cont.join(ytdays).join(realdays)
print('== spotify-file contenders:',len(cont),'with any YT rows',cont.yt_days.notna().sum(),'none',cont.yt_days.isna().sum())
print(cont.sort_values('peak')[['artist','title','peak','days','maxs','yt_days','yt_real_d','nvid']].to_string())
# coverage ratio: of spotify days for contender in window, share with YT real row
spd=sp[sp.polymarket_contender][['date','track_id','rank','streams']]
ytsong=m.groupby(['date','spotify_track_id']).agg(views=('views_24h','sum'),est=('estimated','max'),nv=('video_id','size')).reset_index().rename(columns={'spotify_track_id':'track_id'})
j=spd.merge(ytsong,on=['date','track_id'],how='left')
print('contender song-days in spotify file',len(j),'with YT row',j.views.notna().mean(),'with REAL YT row',(j.views.notna()&(j.est==False)).mean())
for k in [1,3,5,10]:
    jj=j[j['rank']<=k]; print(f' rank<={k}: n={len(jj)} YT any={jj.views.notna().mean():.3f} real={(jj.views.notna()&(jj.est==False)).mean():.3f}')
allsp=sp[['date','track_id','rank']].merge(ytsong,on=['date','track_id'],how='left')
for k in [1,3,5,10,50,200]:
    jj=allsp[allsp['rank']<=k]; print(f' ALL songs rank<={k}: n={len(jj)} YT any={jj.views.notna().mean():.3f}')
# polymarket spotify_global real markets: map to spotify file
def nrm(s):
    s=unicodedata.normalize('NFKD',str(s)).lower(); s=re.sub(r'\(.*?\)|\[.*?\]','',s); return re.sub(r'[^a-z0-9]','',s)
g=mk[(mk.volume_shares>0)]
print('== markets real rows',len(g), g.family.value_counts().to_dict())
sg=g[g.family=='spotify_global'].copy(); sg['k']=sg.song.map(nrm)
spc['k']=spc.title.map(nrm)
songs=sg.groupby('k').agg(song=('song','first'),artist=('artist','first'),n=('market_id','size'),wins=('won','sum')).reset_index()
songs['in_sp']=songs.k.isin(spc.k)
ytk=set(m.spotify_title.map(nrm))
songs['in_yt']=songs.k.isin(ytk)
print('distinct spotify_global market songs',len(songs),'in spotify file by title',songs.in_sp.sum(),'in YT matched',songs.in_yt.sum())
print('winners (won==1) songs:',(songs.wins>0).sum(),'of which in YT:',((songs.wins>0)&songs.in_yt).sum())
print(songs[(songs.wins>0)].to_string())
print(songs[~songs.in_yt].sort_values('n',ascending=False).head(60).to_string())
# FALSE NEGATIVES: unmatched videos whose title contains a spotify song's title+artist tokens
def toks(s):
    s=unicodedata.normalize('NFKD',str(s)).lower(); return set(re.sub(r'[^a-z0-9 ]',' ',s).split())
um=yt[yt.spotify_title.isna()].groupby('video_id').agg(video_title=('video_title','first'),days=('date','size'),views=('views_24h','sum')).reset_index()
um['tk']=um.video_title.map(toks)
cand=spc[(spc.peak<=50)].copy()
cand['tt']=cand.title.map(lambda s:toks(re.sub(r'\(.*?\)|\[.*?\]| - .*$','',s))); cand['at']=cand.artist.map(toks)
rows=[]
for tid,r in cand.iterrows():
    if not r.tt or not r.at: continue
    hit=um[um.tk.map(lambda s: r.tt<=s and r.at<=s)]
    for _,h in hit.iterrows(): rows.append((r.artist,r.title,r.peak,r.sp_cont,h.video_title,h.days,h.views))
fn=pd.DataFrame(rows,columns=['artist','title','peak','cont','video_title','days','views'])
print('== possible FALSE NEGATIVES (unmatched video contains artist+title of a Spotify top-50 song):',len(fn),'videos; songs',fn.groupby(['artist','title']).ngroups,'rows',fn.days.sum())
print(fn.sort_values('views',ascending=False).head(60).to_string())
# estimated rows: linear interp check
yt['d']=pd.to_datetime(yt.date)
p=yt.pivot(index='d',columns='video_id',values='views_24h'); e=yt.groupby('d').estimated.first()
errs=[];n=0;noneigh=0
for d in e[e].index:
    prev=d-pd.Timedelta(days=1); nxt=d+pd.Timedelta(days=1)
    if prev in e.index and nxt in e.index and not e[prev] and not e[nxt]:
        a=p.loc[prev];b=p.loc[nxt];c=p.loc[d]
        ok=c.notna()
        both=ok&a.notna()&b.notna()
        n+=ok.sum(); noneigh+=(ok&~both).sum()
        errs+=list(((c[both]-(a[both]+b[both])/2)/c[both]).abs())
errs=pd.Series(errs)
print('== single-gap est rows',n,'lacking a neighbour on one side',noneigh,'; |rel err vs midpoint| median',errs.median(),'p95',errs.quantile(.95),'share<0.1%',(errs<0.001).mean())
# overlap of video set est-day vs neighbours
