import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_colwidth',60)
R=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"
yt=pd.read_csv(R+r"\YoutubeSpotify-data\youtube_daily.csv")
sp=pd.read_csv(R+r"\YoutubeSpotify-data\spotify_daily.csv")

print(len(yt), yt.date.min(), yt.date.max(), yt.date.nunique())
d=yt.groupby('date').agg(n=('video_id','size'),est=('estimated','max'),estmin=('estimated','min'),nasof=('as_of_eastern','nunique'))
print(d.n.value_counts()); print('est days',d.est.sum(), 'mixed',(d.est!=d.estmin).sum(), 'asof per day',d.nasof.value_counts().to_dict())
alld=pd.date_range(yt.date.min(),yt.date.max()).strftime('%Y-%m-%d'); print('missing',sorted(set(alld)-set(d.index)))
print(yt.as_of_eastern.head(10).tolist()); print(yt[yt.estimated].as_of_eastern.head(5).tolist())
print(yt.isna().mean())
print('dup date,video',yt.duplicated(['date','video_id']).sum())
# est runs
e=d.est.astype(int).reindex(alld).fillna(-1)
runs=[];c=0
for v in e:
    if v==1:c+=1
    else:
        if c:runs.append(c)
        c=0
print('est run lengths',pd.Series(runs).value_counts().to_dict())
print(d[d.est].index.tolist())
print(sp.date.min(),sp.date.max(),sp.date.nunique()); print(sp.streams_source.value_counts(normalize=True))
print(sp.polymarket_contender.sum(), sp[sp.polymarket_contender].track_id.nunique())
