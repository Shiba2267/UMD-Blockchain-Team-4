import re, os, json, html, pandas as pd
from bs4 import BeautifulSoup
D=r"strategy/data_ext/probe_leading"
def A(x): print(str(x).encode('ascii','replace').decode()[:900])
# billboard live dated page parse
t=open(os.path.join(D,'bb_hot100_20260314_live.html'),encoding='utf-8',errors='replace').read()
s=BeautifulSoup(t,'html.parser')
rows=s.select('div.o-chart-results-list-row-container')
A(('bb rows',len(rows)))
for r in rows[:3]:
    A((r.select_one('h3#title-of-a-story').get_text(strip=True), [x.get_text(strip=True) for x in r.select('li.o-chart-results-list__item span.c-label')][:8]))
# shazam csv
A(open(os.path.join(D,'shazam_us_live.csv'),encoding='utf-8',errors='replace').read()[:400])
# shazam wayback page: is chart JSON embedded?
t=open(os.path.join(D,'raw','shazam_us_20260415.html'),encoding='utf-8',errors='replace').read()
i=t.find('trackName'); A(html.unescape(t[i-300:i+500]))
# genius homepage snapshot
t=open(os.path.join(D,'raw','genius_20260315.html'),encoding='utf-8',errors='replace').read()
s=BeautifulSoup(t,'html.parser')
items=s.select('[class*=ChartItem]'); A(('genius ChartItem nodes',len(items)))
A([x.get_text(' ',strip=True)[:80] for x in s.select('a[class*=ChartItem]')][:6])
A(('PRELOADED' , '__PRELOADED_STATE__' in t, t.count('"pageviews"'), t.count('pageviews')))
# lastfm chart snapshot
t=open(os.path.join(D,'raw','lastfm_charts_20260315.html'),encoding='utf-8',errors='replace').read()
s=BeautifulSoup(t,'html.parser'); tb=s.find('table')
A([' | '.join(c.get_text(' ',strip=True) for c in r.find_all('td'))[:120] for r in tb.find_all('tr')[1:4]])
A(('rows',len(tb.find_all('tr')), re.findall(r'chart[^<]{0,80}(?:week|Week)[^<]{0,60}',t)[:3]))
# kworb listeners sample -> csv
t=open(os.path.join(D,'raw','kworb_listeners_20260315.html'),encoding='utf-8',errors='replace').read()
df=pd.read_html(__import__('io').StringIO(t))[0]; df.head(300).to_csv(os.path.join(D,'kworb_listeners_20260315_top300.csv'),index=False); A(df.head(3).to_string())
# kworb pop oddness
for n in ['raw/kworb_pop_20260315.html','kworb_pop_live.html']:
    t=open(os.path.join(D,n),encoding='utf-8',errors='replace').read(); s=BeautifulSoup(t,'html.parser')
    A((n, s.get_text(' ',strip=True)[180:330]))
    A([' | '.join(c.get_text(strip=True) for c in r.find_all(['th','td']))[:110] for r in s.find('table').find_all('tr')[:5]])
# kworb radio live
t=open(os.path.join(D,'kworb_radio_live.html'),encoding='utf-8',errors='replace').read()
df=pd.read_html(__import__('io').StringIO(t))[0]; A(df.head(6).to_string()); df.to_csv(os.path.join(D,'kworb_radio_live.csv'),index=False)
# tiktok cc
t=open(os.path.join(D,'raw','tiktok_cc_20260215.html'),encoding='utf-8',errors='replace').read()
m=re.search(r'__NEXT_DATA__[^>]*>(.*?)</script>',t,re.S); A(m.group(1)[:1500] if m else 'none')
# spotify embed TTH
t=open(os.path.join(D,'spotify_embed_tth_live.html'),encoding='utf-8',errors='replace').read()
m=re.search(r'__NEXT_DATA__[^>]*>(.*?)</script>',t,re.S)
if m:
    j=json.loads(m.group(1)); js=json.dumps(j); A(re.findall(r'"title": "([^"]+)", "subtitle": "([^"]+)"',js)[:6]); A(('n tracks',len(re.findall(r'"uri": "spotify:track:',js))))
# wikipedia album list subpage via API
import requests
UA={'User-Agent':'Mozilla/5.0 (compatible; research-probe/1.0)'}
r=requests.get('https://en.wikipedia.org/w/api.php',params={'action':'parse','page':'List of 2026 albums (July–December)','prop':'wikitext','format':'json'},headers=UA,timeout=40)
w=r.json().get('parse',{}).get('wikitext',{}).get('*','')
open(os.path.join(D,'wiki_list_2026_albums_JulDec.wikitext'),'w',encoding='utf-8').write(w)
A(('album list wikitext len',len(w),'rows ~',w.count('\n|-')))
i=w.find('===December'); A(w[i:i+1500] if i>0 else w[:800])
r=requests.get('https://en.wikipedia.org/w/api.php',params={'action':'query','prop':'revisions','titles':'List of 2026 albums (July–December)','rvlimit':3,'rvprop':'timestamp|size|ids','rvstart':'2026-09-20T00:00:00Z','rvdir':'older','format':'json'},headers=UA,timeout=40)
A(r.text[:500])
