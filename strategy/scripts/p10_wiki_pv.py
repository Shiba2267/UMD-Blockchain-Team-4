"""Resolve Wikipedia articles for Polymarket contender songs + artists and pull daily pageviews."""
import pandas as pd, requests, time, json, os, re, urllib.parse as up
UA={'User-Agent':'music-chart-research-probe/0.1 (student research script; python-requests)'}
D=r"strategy/data_ext/probe_leading"
m=pd.read_csv(r"polymarket-history/data/markets.csv")
m=m[(m.volume_shares>0)&(m['rank']==1)].copy()
m['song']=m.song.str.replace('�',"'").str.strip(); m['artist']=m.artist.astype(str).str.strip()
m=m[~m.song.str.match(r'^(Song [A-Z]|Other)',na=True)]
songs=m.groupby(['song','artist']).agg(n=('market_id','size'),vol=('volume_shares','sum'),wins=('won','sum')).reset_index().sort_values('vol',ascending=False)
print('unique contender songs',len(songs))
songs=songs.head(160)
cache_p=os.path.join(D,'wiki_title_map.json')
cache=json.load(open(cache_p)) if os.path.exists(cache_p) else {}
S=requests.Session(); S.headers.update(UA)
def search(q):
    for a in range(4):
        r=S.get('https://en.wikipedia.org/w/api.php',params={'action':'query','list':'search','srsearch':q,'srlimit':3,'format':'json'},timeout=30)
        if r.status_code==200: break
        time.sleep(5*(a+1))
    return [x['title'] for x in r.json()['query']['search']]
def norm(s): return re.sub(r'[^a-z0-9]','',s.lower())
for _,r in songs.iterrows():
    k=f'{r.song}|{r.artist}'
    if k in cache: continue
    a1=r.artist.split(',')[0]
    try:
        res=search(f'{r.song} {a1} song')
    except Exception as e:
        print('err',k,e); time.sleep(3); continue
    pick=None
    for t in res:
        base=re.sub(r'\s*\(.*\)$','',t)
        if norm(base)==norm(r.song) or norm(r.song) in norm(base): pick=t; break
    cache[k]={'song_title':pick,'cands':res}
    time.sleep(0.6)
json.dump(cache,open(cache_p,'w'),indent=1)
print('resolved',sum(1 for v in cache.values() if v['song_title']),'of',len(cache))
artists=sorted({a.split(',')[0].strip() for a in songs.artist})
rows=[]
def pv(title,kind,key):
    u='https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/'+up.quote(title.replace(' ','_'),safe='')+'/daily/20251001/20261129'
    try:
        for a in range(6):
            r=S.get(u,timeout=30)
            if r.status_code in (200,404): break
            time.sleep(float(r.headers.get('retry-after') or 20)+2)
        if r.status_code!=200: return 0
        for it in r.json()['items']: rows.append((kind,key,title,it['timestamp'][:8],it['views']))
        return 1
    except Exception as e: return 0
ok=0
for k,v in cache.items():
    if v['song_title']: ok+=pv(v['song_title'],'song',k); time.sleep(1.6)
print('song pv ok',ok,flush=True)
ok=0
for a in artists:
    ok+=pv(a,'artist',a); time.sleep(1.6)
print('artist pv ok',ok,'of',len(artists))
df=pd.DataFrame(rows,columns=['kind','key','wiki_title','date','views'])
df.to_csv(os.path.join(D,'wiki_pageviews_contenders.csv'),index=False)
print(df.groupby('kind').agg(n=('views','size'),keys=('key','nunique')))
