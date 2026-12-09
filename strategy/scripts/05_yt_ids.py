import pandas as pd, numpy as np, sys
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
pd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_rows',400)
R=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"
yt=pd.read_csv(R+r"\YoutubeSpotify-data\youtube_daily.csv")
sp=pd.read_csv(R+r"\YoutubeSpotify-data\spotify_daily.csv")
g=sp.groupby(['artist','title','track_id']).agg(days=('date','size'),first=('date','min'),last=('date','max'),peak=('rank','min'),cont=('polymarket_contender','max')).reset_index()
multi=g[g.groupby(['artist','title']).track_id.transform('nunique')>1]
print('artist+title with >1 track_id:',multi.groupby(['artist','title']).ngroups,' of',g.groupby(['artist','title']).ngroups)
ytids=set(yt.spotify_track_id.dropna())
multi['yt_matched_to_this_id']=multi.track_id.isin(ytids)
print(multi.to_string())
# overlap dates between twin ids?
for (a,t),grp in multi.groupby(['artist','title']):
    ids=grp.track_id.tolist()
    d=[set(sp[sp.track_id==i].date) for i in ids]
    print(a,'|',t,'| overlapping dates:',len(set.intersection(*d)))
