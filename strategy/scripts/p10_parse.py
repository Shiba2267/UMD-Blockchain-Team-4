import re, os, json, html
from bs4 import BeautifulSoup
D=r"strategy/data_ext/probe_leading/raw"
def rd(n): return open(os.path.join(D,n),encoding='utf-8',errors='replace').read()
# Apple Music
for n in ['am_top100_usa_20260315.html','am_top100_global_20251220.html']:
    t=rd(n)
    m=re.search(r'<script[^>]*id="?serialized-server-data"?[^>]*>(.*?)</script>',t,re.S)
    print(n,'serialized' , bool(m), 'ld+json',t.count('application/ld+json'))
    s=BeautifulSoup(t,'html.parser')
    for sc in s.find_all('script',type='application/ld+json'):
        try:
            j=json.loads(sc.string)
            tr=j.get('track') or j.get('tracks') or []
            print('  ld keys',list(j.keys())[:12],'ntracks',len(tr), 'dateModified',j.get('dateModified'))
            for x in tr[:5]: print('   ',x.get('name'),'|',x.get('url','')[:60])
        except Exception as e: print('  lderr',e)
    if m:
        j=json.loads(m.group(1)); js=json.dumps(j)
        names=re.findall(r'"title": "([^"]+)", "(?:artistName|subtitleLinks)',js)
        print('  serialized size',len(js), 'trackLockup count',js.count('trackLockup'), js.count('"artistName"'))
for n in ['kworb_radio_20260315.html','kworb_pop_20260315.html','kworb_apple_us_20260215.html','kworb_apple_songs_20260515.html','kworb_yt_us_20260315.html','kworb_listeners_20260315.html']:
    t=rd(n); s=BeautifulSoup(t,'html.parser')
    print('\n==',n, (s.title.string if s.title else ''))
    txt=s.get_text(' ',strip=True)[:300]; print('  ',txt.encode('ascii','replace').decode())
    for tb in s.find_all('table')[:2]:
        rows=tb.find_all('tr')
        print('  table rows',len(rows))
        for r in rows[:4]: print('   ',' | '.join(c.get_text(strip=True) for c in r.find_all(['th','td']))[:230].encode('ascii','replace').decode())
t=rd('sp_tth_20260315.html'); print('\n== spotify tth',len(t), BeautifulSoup(t,'html.parser').get_text(' ',strip=True)[:300])
t=rd('genius_20260315.html'); print('\n== genius', 'chart' in t.lower(), t.count('ChartItem'), t.count('chart_item'), t.count('pageviews'))
i=t.find('pageviews'); print(html.unescape(t[i-600:i+200]).encode('ascii','replace').decode() if i>0 else '')
t=rd('lastfm_charts_20260315.html'); s=BeautifulSoup(t,'html.parser')
print('\n== lastfm'); 
for tb in s.find_all('table')[:3]:
    for r in tb.find_all('tr')[:4]: print('   ',' | '.join(c.get_text(' ',strip=True) for c in r.find_all(['th','td']))[:200].encode('ascii','replace').decode())
t=rd('shazam_us_20260415.html'); print('\n== shazam',len(t)); 
for k in ['Choosin','SWIM','Babydoll','Drop Dead','"title"','trackName']: print('  ',k,t.count(k))
t=rd('tiktok_cc_20260215.html'); print('\n== tiktok cc',len(t), t.count('"title"'), t.count('rank'))
i=t.find('__NEXT_DATA__'); print('  next data',i); 
m=re.search(r'__NEXT_DATA__[^>]*>(.*?)</script>',t,re.S)
if m:
    js=m.group(1); print('  ',len(js)); print('  titles',re.findall(r'"title":"([^"]+)","author":"([^"]+)"',js)[:10]); print(re.findall(r'"(period|countryCode|country_code|rank)":"?([^",}]+)',js)[:8])
t=rd('yt_charts_us_20260315.html'); print('\n== yt charts',len(t), BeautifulSoup(t,'html.parser').get_text(' ',strip=True)[:200])
t=rd('melon_20260315.html'); s=BeautifulSoup(t,'html.parser'); print('\n== melon rows',len(s.select('tr.lst50, tr.lst100')))
