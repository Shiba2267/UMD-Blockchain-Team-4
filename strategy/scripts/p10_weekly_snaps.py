"""For each Billboard Hot 100 #1 event: fetch mid-tracking-week Wayback snapshots of
(a) Apple Music 'Top 100: USA' playlist page and (b) kworb Billboard Radio Songs Estimates. Save parsed CSVs only."""
import pandas as pd, requests, time, json, os, re, sys
from bs4 import BeautifulSoup
UA={'User-Agent':'Mozilla/5.0 (compatible; research-probe/1.0)'}
D=r"strategy/data_ext/probe_leading"
m=pd.read_csv(r"polymarket-history/data/markets.csv")
ev=m[(m.family=='billboard_hot100')&(m['rank']==1)&(m.volume_shares>0)&(m.won==1)].copy()
ev['wed']=pd.to_datetime(ev.week_end_date).dt.tz_localize(None).dt.normalize()
def track_thu(d):
    t=d-pd.Timedelta(days=4)
    while t.dayofweek!=3: t-=pd.Timedelta(days=1)
    return t
ev['track_thu']=ev.wed.apply(track_thu)
targets=sorted(set(ev.track_thu))
S=requests.Session(); S.headers.update(UA)
def wb(url,ts):
    for a in range(4):
        try:
            r=S.get(f'https://web.archive.org/web/{ts}id_/{url}',timeout=90)
            if r.status_code==200:
                mt=re.search(r'/web/(\d{14})',r.url)
                return r.content.decode('utf-8','replace'), (mt.group(1) if mt else None)
            print('  http',r.status_code); time.sleep(10)
        except Exception as e:
            print('  err',str(e)[:80]); time.sleep(20*(a+1))
    return '',None
AM='https://music.apple.com/us/playlist/top-100-usa/pl.606afcbb70264d2eb2b51d8dbcfa6a12'
am_p=os.path.join(D,'apple_top100_usa_weekly_samples.csv'); rd_p=os.path.join(D,'kworb_radio_weekly_samples.csv')
am=pd.read_csv(am_p,dtype=str) if os.path.exists(am_p) else pd.DataFrame(columns=['track_thu','snap_ts','pos','name','artist','url'])
rd=pd.read_csv(rd_p,dtype=str) if os.path.exists(rd_p) else pd.DataFrame()
for thu in targets:
    key=str(thu.date()); mon=(thu-pd.Timedelta(days=3)).strftime('%Y%m%d')+'120000'
    if key not in set(am.track_thu):
        t,ts=wb(AM,mon)
        rows=[]
        if t:
            s=BeautifulSoup(t,'html.parser')
            for sc in s.find_all('script',type='application/ld+json'):
                try:
                    j=json.loads(sc.string)
                    for i,x in enumerate(j.get('track',[])): rows.append((key,ts,i+1,x.get('name'),(x.get('byArtist') or {}).get('name') if isinstance(x.get('byArtist'),dict) else (x.get('byArtist')[0].get('name') if x.get('byArtist') else None),x.get('url')))
                except Exception as e: pass
        print('AM',key,ts,len(rows)); sys.stdout.flush()
        if rows:
            am=pd.concat([am,pd.DataFrame(rows,columns=am.columns)]); am.to_csv(am_p,index=False)
        time.sleep(5)
    if len(rd)==0 or key not in set(rd.track_thu):
        t,ts=wb('https://kworb.net/radio/',mon)
        if t:
            s=BeautifulSoup(t,'html.parser'); tb=s.find('table')
            if tb:
                hdr=[c.get_text(strip=True) for c in tb.find('tr').find_all(['th','td'])]
                rows=[[c.get_text(strip=True) for c in r.find_all('td')] for r in tb.find_all('tr')[1:]]
                rows=[r for r in rows if len(r)==len(hdr)]
                df=pd.DataFrame(rows,columns=hdr); df.insert(0,'snap_ts',ts); df.insert(0,'track_thu',key)
                pg=s.get_text(' ',strip=True); md=re.search(r'Estimates\s*\|\s*\D*(\d{4})\D+(\d{2})\D+(\d{2})',pg)
                df['page_date']='-'.join(md.groups()) if md else None
                rd=pd.concat([rd,df]); rd.to_csv(rd_p,index=False)
                print('RD',key,ts,len(df),df.page_date.iloc[0] if len(df) else None); sys.stdout.flush()
        time.sleep(5)
print('done',am.track_thu.nunique(),rd.track_thu.nunique() if len(rd) else 0)
