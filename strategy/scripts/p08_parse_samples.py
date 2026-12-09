import json,re,sys,os
from bs4 import BeautifulSoup
import pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_colwidth',50)
D=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy\data_ext\probe_billboard"
def rd(f): return open(os.path.join(D,f),encoding='utf-8',errors='replace').read()
# --- GitHub mirror
j=json.loads(rd('gh_mh_2026-11-14.json')); print('GH date',j['date'],len(j['data']),j['data'][:3])
r=json.loads(rd('gh_mh_recent.json')); print('GH recent date',r['date'],r['data'][:2])
v=json.loads(rd('gh_mh_valid_dates.json')); print('valid dates',len(v),v[:2],v[-8:])
# --- billboard html
def parse_bb(f):
    s=BeautifulSoup(rd(f),'html.parser')
    rows=[]
    for c in s.select('div.o-chart-results-list-row-container'):
        ul=c.select_one('ul.o-chart-results-list-row')
        t=ul.select_one('h3#title-of-a-story'); 
        title=t.get_text(strip=True)
        artist=t.find_next('span').get_text(strip=True)
        nums=[x.get_text(strip=True) for x in ul.select('li.o-chart-results-list__item > span.c-label')]
        rows.append((title,artist,nums))
    return s,rows
for f in ['bb_hot100_2026-11-14.html','bb_hot100_2026-01-17.html','bb_hot100_current.html']:
    s,rows=parse_bb(f)
    txt=s.get_text(' ',strip=True)
    m=re.search(r'Week of ([A-Z][a-z]+ \d+, \d{4})',txt)
    print('BB',f,'rows',len(rows),'| title:',m.group(0) if m else None)
    for r_ in rows[:3]: print('   ',r_)
# --- kworb tables
for f in ['kworb_radio.html','kworb_itunes_us.html','kworb_spotify_us_daily.html','kworb_spotify_us_weekly.html','kworb_apple_us.html','kworb_youtube_us.html']:
    h=rd(f); s=BeautifulSoup(h,'html.parser')
    print('=====',f,'| title:',s.title.get_text() if s.title else None)
    hdr=s.get_text(' ',strip=True)[:300]; print('  head:',hdr)
    try:
        from io import StringIO
        t=pd.read_html(StringIO(h))
        for x in t[:2]: print('  table',x.shape); print(x.head(4).to_string())
    except Exception as e: print('  no table',e)
