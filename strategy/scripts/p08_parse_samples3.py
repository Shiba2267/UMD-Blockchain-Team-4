import sys; sys.stdout.reconfigure(encoding="utf-8",errors="replace")
import json,re,os
from io import StringIO
from bs4 import BeautifulSoup
import pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_colwidth',70)
D=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy\data_ext\probe_billboard"
def rd(f): return open(os.path.join(D,f),encoding='utf-8',errors='replace').read()
for f in ['bb_radio_songs_2026-11-14.html','bb_streaming_songs_2026-11-14.html','bb_digital_song_sales_2026-11-14.html']:
    s=BeautifulSoup(rd(f),'html.parser'); rows=[]
    for c in s.select('div.o-chart-results-list-row-container'):
        t=c.select_one('h3#title-of-a-story'); rows.append((t.get_text(strip=True),t.find_next('span').get_text(strip=True)))
    m=re.search(r'Week of ([A-Z][a-z]+ \d+, \d{4})',s.get_text(' ',strip=True)); print(f,len(rows),m.group(0) if m else None,rows[:4])
h=rd('hdd_song_revenue.html'); s=BeautifulSoup(h,'html.parser'); tx=s.get_text(' ',strip=True); print('HDD:',tx[:150]); i=tx.find('Choosin'); print(tx[max(0,i-600):i+500])
try:
    t=pd.read_html(StringIO(h)); print('hdd tables',[x.shape for x in t]); print(t[0].head(6).to_string())
except Exception as e: print('hdd no table',e)
print('nitter:',BeautifulSoup(rd('nitter_totc.html'),'html.parser').get_text(' ',strip=True)[:300])
j=json.loads(rd('bb_wp_posts_search.json')); print('WP posts',len(j)); 
for x in j[:20]: print('  ',x['date_gmt'],x['title']['rendered'][:90],x['link'][:90])
h=rd('kworb_pop_20261105.html'); s=BeautifulSoup(h,'html.parser'); print('POP ARCH:',s.get_text(' ',strip=True)[90:260]); t=pd.read_html(StringIO(h))[0]; print(t.shape); print(t.iloc[:6,:8].to_string())
for f in ['cdx_kworb_us_daily.json','cdx_kworb_us_weekly.json','cdx_kworb_apple_us.json','cdx_kworb_yt_us.json','cdx_hdd_song_revenue.json','cdx_bb_hot100.json']:
    try:
        j=json.loads(rd(f)); ts=[r[0] for r in j[1:]]; days=sorted(set(t[:8] for t in ts))
        print(f,'snapshots',len(ts),'distinct days',len(days),days[:1],days[-1:], 'of', len(pd.date_range('2025-10-01','2026-11-30')),'days' )
        if 'bb_hot100' in f: print('   ',ts)
    except Exception as e: print(f,'ERR',e,rd(f)[:200])
