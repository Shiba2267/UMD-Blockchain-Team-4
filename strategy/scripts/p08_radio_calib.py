"""Compare kworb radio audience (daily archive) with Billboard-reported weekly airplay audience; check Spotify US share of Billboard streams."""
import sys; sys.stdout.reconfigure(encoding="utf-8",errors="replace")
import requests,time,os,re,pandas as pd,numpy as np
from io import StringIO
pd.set_option('display.width',250)
R=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"; D=R+r"\strategy\data_ext\probe_billboard"
H={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36'}
os.makedirs(D+r"\kworb_radio",exist_ok=True)
def radio(day):
    p=D+rf"\kworb_radio\{day}.html"
    if not os.path.exists(p):
        r=requests.get(f'https://kworb.net/radio/archives/{day}.html',headers=H,timeout=30); 
        if r.status_code!=200: return None
        open(p,'wb').write(r.content); time.sleep(1.0)
    t=pd.read_html(StringIO(open(p,encoding='utf-8',errors='replace').read()))[0]; t=t[t.Pos.notna()]; return t
# (chart_date, tracking week Fri..Thu, song regex, billboard airplay audience (M), billboard streams (M)) from the Monday articles fetched
cases=[('2026-01-24','2026-01-09','2026-01-15','I Just Might',32.6,23.5),('2026-02-14','2026-01-30','2026-02-05','Choosin',34.4,22.1),
       ('2026-06-13','2026-05-29','2026-06-04','hate that i made you',18.9,23.6),('2026-10-10','2026-09-25','2026-10-01','Patient Zero',28.5,34.5),
       ('2026-11-07','2026-10-23','2026-10-29','Choosin',57.8,19.2),('2026-11-14','2026-10-30','2026-11-05','Choosin',53.0,18.8)]
sp=pd.read_csv(R+r"\YoutubeSpotify-data\spotify_daily.csv",parse_dates=['date'])
rows=[]
for cd,fri,thu,pat,aud,strm in cases:
    days=pd.date_range(fri,thu); vals=[]; rk=[]
    for d in list(days)+[days[-1]+pd.Timedelta(days=1)]:
        t=radio(d.strftime('%Y%m%d'))
        if t is None: vals.append(np.nan); rk.append(np.nan); continue
        x=t[t['Artist and Title'].str.contains(pat,case=False,na=False)]
        vals.append(float(x.Aud.iloc[0]) if len(x) else np.nan); rk.append(float(x.Pos.iloc[0]) if len(x) else np.nan)
    s=sp[(sp.date>=fri)&(sp.date<=thu)&sp.title.str.contains(pat,case=False,na=False)]
    s=s[s.title==s.title.value_counts().index[0]] if len(s) else s
    rows.append(dict(chart_date=cd,song=pat,bb_aud_M=aud,kworb_aud_thu=vals[6],kworb_aud_fri_after=vals[7],kworb_aud_first_day=vals[0],kworb_pos_thu=rk[6],ratio_bb_over_kworb_thu=round(aud/vals[6],2) if vals[6]==vals[6] else None,
        bb_streams_M=strm,spot_us_days=int(s.us_streams.notna().sum()),spot_us_week_M=round(s.us_streams.sum()/1e6,2) if s.us_streams.notna().sum()==7 else None,spot_global_week_M=round(s.streams.sum()/1e6,2) if len(s)==7 else None))
o=pd.DataFrame(rows); o['spot_us_share_of_bb']=(o.spot_us_week_M/o.bb_streams_M).round(2); print(o.to_string())
o.to_csv(D+r"\calib_radio_streams_vs_billboard.csv",index=False)
t=radio('20261105'); print('kworb radio 2026-11-05 rows:',len(t),'| Aud is in millions; min Aud listed',t.Aud.min())
print('spotify_daily us_streams coverage by month (share of rows non-null):'); print((sp.assign(mo=sp.date.dt.to_period('M')).groupby('mo').us_streams.apply(lambda s:round(s.notna().mean(),2))).to_dict())
top=sp[sp['rank']<=10]; print('us_streams coverage among global top-10 rows by month:',top.assign(mo=top.date.dt.to_period('M')).groupby('mo').us_streams.apply(lambda s:round(s.notna().mean(),2)).to_dict())
