import sys; sys.stdout.reconfigure(encoding="utf-8",errors="replace")
import json,re,os
from io import StringIO
from bs4 import BeautifulSoup
import pandas as pd
import xml.etree.ElementTree as ET
pd.set_option('display.width',250); pd.set_option('display.max_colwidth',60)
D=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy\data_ext\probe_billboard"
def rd(f): return open(os.path.join(D,f),encoding='utf-8',errors='replace').read()
for f in ['kworb_radio_20261105.html','kworb_radio_20251001.html','kworb_radio_20260115.html']:
    h=rd(f); s=BeautifulSoup(h,'html.parser'); print('==',f,s.get_text(' ',strip=True)[150:330])
    t=pd.read_html(StringIO(h))[0]; print(t.shape, list(t.columns)); print(t.head(5).to_string())
h=rd('kworb_itunes_us_chart.html'); s=BeautifulSoup(h,'html.parser'); print('== itunes us chart',s.get_text(' ',strip=True)[100:260]); t=pd.read_html(StringIO(h))[0]; print(t.shape); print(t.head(5).to_string())
h=rd('kworb_youtube_us_daily.html'); s=BeautifulSoup(h,'html.parser'); print('== yt us daily',s.get_text(' ',strip=True)[100:400])
try:
    t=pd.read_html(StringIO(h))[0]; print(t.shape); print(t.head(5).to_string())
except Exception as e: print('no table',e)
h=rd('kworb_youtube_archive.html'); L=re.findall(r'href="([^"]+)"',h); print('== yt archive links',len(L),[x for x in L if 'us' in x.lower()][:10], L[20:30])
h=rd('kworb_spotify_us_daily_totals.html'); s=BeautifulSoup(h,'html.parser'); print('== sp us totals',s.get_text(' ',strip=True)[100:500])
# pop archive page sample: latest
idx=rd('kworb_pop_archive_index.html'); L=re.findall(r'href="(\d{8})\.html"',idx); print('== pop archive n',len(L),L[0],L[-1]); 
import pandas as pd
dd=pd.to_datetime(pd.Series(L)); rng=pd.date_range('2025-10-01','2026-11-30'); print('missing days since 2025-10-01:',[d.strftime('%Y%m%d') for d in rng if d not in set(dd)])
# billboard feed
x=ET.fromstring(rd('bb_chartbeat_feed.xml').encode('utf-8'))
items=x.findall('.//item'); print('== chart-beat feed items',len(items))
for it in items[:40]:
    t=it.findtext('title'); 
    if 'Hot 100' in t or 'No. 1' in t: print('  ',it.findtext('pubDate'),'|',t,'|',it.findtext('link'))
print('oldest item',items[-1].findtext('pubDate'))
# apple
j=json.loads(rd('apple_rss_most_played_us.json')); f=j['feed']; print('== apple most-played',f['title'],f['updated'],len(f['results']),[(r['name'],r['artistName']) for r in f['results'][:3]])
j=json.loads(rd('itunes_rss_topsongs_us.json')); f=j['feed']; print('== itunes top songs',f['updated']['label'],len(f['entry']),[(e['im:name']['label'],e['im:artist']['label'],e['im:price']['label']) for e in f['entry'][:5]])
# wiki
w=rd('wiki_2026_raw.txt'); print('== wiki len',len(w)); i=w.find('{| class'); print(w[i:i+1800])
# hdd
h=rd('hdd_charts.html'); s=BeautifulSoup(h,'html.parser'); tx=s.get_text(' ',strip=True); i=tx.find('TOP 50'); print('== hdd',tx[:100]); 
for k in ['Streaming Songs','streaming songs','Song Revenue','SONG','Songs']:
    print(k, len(re.findall(k,h)))
