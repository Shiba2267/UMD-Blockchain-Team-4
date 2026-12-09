import pandas as pd, numpy as np, re, unicodedata, sys
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
pd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_colwidth',80); pd.set_option('display.max_rows',400)
R=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"
yt=pd.read_csv(R+r"\YoutubeSpotify-data\youtube_daily.csv")
sp=pd.read_csv(R+r"\YoutubeSpotify-data\spotify_daily.csv")
def toks(s):
    s=unicodedata.normalize('NFKD',str(s)).lower(); return set(re.sub(r'[^a-z0-9 ]',' ',s).split())
song=sp.groupby(['artist','title']).agg(peak=('rank','min'),cont=('polymarket_contender','max'),days=('date','size')).reset_index()
um=yt[yt.spotify_title.isna()].groupby('video_id').agg(video_title=('video_title','first'),days=('date','size'),views=('views_24h','sum')).reset_index()
um['tk']=um.video_title.map(toks)
song['tt']=song.title.map(lambda s:toks(re.sub(r'\(.*?\)|\[.*?\]| - .*$','',s))); song['ar']=song.artist.map(toks)
rows=[]
for _,r in song.iterrows():
    if not r.tt: continue
    for _,h in um[um.tk.map(lambda s: r.tt<=s)].iterrows():
        rows.append((r.artist,r.title,r.peak,r.cont,h.video_title,h.video_id,h.days,h.views, bool(r.ar) and r.ar<=h.tk))
fn=pd.DataFrame(rows,columns=['artist','title','peak','cont','video_title','video_id','days','views','artist_too'])
a=fn[fn.artist_too]
print('STRICT false-neg candidates (artist+title tokens all in an UNMATCHED video title): videos',a.video_id.nunique(),'songs',a.groupby(['artist','title']).ngroups,'video-days',a.drop_duplicates('video_id').days.sum())
print(a.sort_values('views',ascending=False)[['artist','title','peak','cont','video_title','days','views']].head(40).to_string())
b=fn[(~fn.artist_too)&fn.cont&(fn.title.str.len()>=5)]
print('LOOSE (title only) for contenders: videos',b.video_id.nunique())
print(b.sort_values('views',ascending=False)[['artist','title','peak','video_title','days','views']].head(70).to_string())
fn.to_csv(R+r"\strategy\data_ext\05_yt_false_negative_candidates.csv",index=False)
# interpolation check
yt['d']=pd.to_datetime(yt.date)
p=yt.pivot(index='d',columns='video_id',values='views_24h'); e=yt.groupby('d').estimated.first()
errs=[];n=0;noneigh=0
for d in e[e].index:
    prev=d-pd.Timedelta(days=1); nxt=d+pd.Timedelta(days=1)
    if prev in e.index and nxt in e.index and not e[prev] and not e[nxt]:
        a_=p.loc[prev];b_=p.loc[nxt];c=p.loc[d]; ok=c.notna(); both=ok&a_.notna()&b_.notna()
        n+=ok.sum(); noneigh+=(ok&~both).sum()
        errs+=list(((c[both]-(a_[both]+b_[both])/2)/c[both]).abs())
errs=pd.Series(errs)
print('single-gap est rows',n,'lacking a real neighbour on one side',noneigh,'; |rel err vs midpoint| median',errs.median(),'p95',errs.quantile(.95),'share<0.1%',(errs<0.001).mean())
# real-day change_vs_prev_day: does it use an estimated prev day?
yt=yt.sort_values(['video_id','d']); yt['pv']=yt.groupby('video_id').views_24h.shift(1); yt['pd_']=yt.groupby('video_id').d.shift(1); yt['pe']=yt.groupby('video_id').estimated.shift(1)
r=yt[~yt.estimated & yt.change_vs_prev_day.notna()]
print('real rows w/ change:',len(r),'prev row is est:',(r.pe==True).mean(),'change==views-prevrow:',np.isclose(r.change_vs_prev_day,r.views_24h-r.pv).mean(),'prev row is exactly 1 day earlier:',((r.d-r.pd_).dt.days==1).mean())
# top-200 threshold & censoring
real=yt[~yt.estimated]
print('rank-200 views threshold on real days:',real[real['rank']==200].views_24h.describe()[['min','50%','max']].to_dict())
print('rank-1:',real[real['rank']==1].views_24h.describe()[['min','50%','max']].to_dict())
