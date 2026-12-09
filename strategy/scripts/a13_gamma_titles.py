import requests, json, re, time, pandas as pd
OUT=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy\data_ext\gamma_event_samples\music_tag_event_titles.csv"
rows=[]
for closed in ("true","false"):
    off=0
    while True:
        r=requests.get("https://gamma-api.polymarket.com/events",params=dict(tag_id=100,closed=closed,limit=50,offset=off),headers={"User-Agent":"curl/8.4.0"},timeout=60)
        if r.status_code!=200: print("http",r.status_code,off); break
        pg=r.json()
        if not pg: break
        for e in pg: rows.append(dict(id=e['id'],title=e['title'],start=e.get('startDate'),end=e.get('endDate'),closed=e.get('closed'),n_markets=len(e.get('markets',[])),volume=e.get('volume')))
        off+=50; time.sleep(0.2)
d=pd.DataFrame(rows); d.to_csv(OUT,index=False); print(len(d),"music-tag events")
m=pd.read_csv(r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\polymarket-history\data\markets.csv")
have=set(m.event_id.astype(str))
d['in_repo']=d.id.astype(str).isin(have)
cand=d[~d.in_repo & d.title.str.contains(r'song|Hot 100|Spotify|Billboard',case=False,regex=True)]
print("in repo:",d.in_repo.sum()," song/chart-like events NOT in repo:",len(cand))
pd.set_option('display.width',220); pd.set_option('display.max_colwidth',90); pd.set_option('display.max_rows',200)
print(cand.sort_values('end')[['id','title','start','end','closed','n_markets','volume']].to_string(index=False))
new=d[~d.in_repo & (d.end.fillna('')>'2026-11-12')]; print("events ending after pull date not in repo:",len(new)); print(new[new.title.str.contains('song|Hot 100',case=False)][['id','title','end','closed']].to_string(index=False))
