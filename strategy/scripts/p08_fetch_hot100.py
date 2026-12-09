"""Download weekly Hot 100 JSON (mhollingshead/billboard-hot-100 mirror) for 2025-10..latest and build a tidy CSV.
Also pulls GitHub commit timestamps for each date file (upper bound on when the chart was public)."""
import json,os,time,requests,pandas as pd
D=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy\data_ext\probe_billboard"
os.makedirs(os.path.join(D,'gh_weeks'),exist_ok=True)
H={'User-Agent':'chart-research-script/0.1'}
v=json.load(open(os.path.join(D,'gh_mh_valid_dates.json')))
dates=[d for d in v if d>='2025-10-01']
rows=[]
for d in dates:
    p=os.path.join(D,'gh_weeks',d+'.json')
    if not os.path.exists(p):
        r=requests.get(f'https://raw.githubusercontent.com/mhollingshead/billboard-hot-100/main/date/{d}.json',headers=H,timeout=30)
        r.raise_for_status(); open(p,'w',encoding='utf-8').write(r.text); time.sleep(0.4)
    j=json.load(open(p,encoding='utf-8'))
    for x in j['data']: rows.append(dict(chart_date=j['date'],**x))
df=pd.DataFrame(rows); df.to_csv(os.path.join(D,'hot100_weekly_2025-10_to_2026-11.csv'),index=False)
print(df.shape, df.chart_date.nunique(), df.chart_date.min(), df.chart_date.max()); print(df.groupby('chart_date').size().value_counts())
# commit times
cp=os.path.join(D,'gh_commit_times.csv')
if not os.path.exists(cp):
    out=[]
    for d in dates:
        r=requests.get('https://api.github.com/repos/mhollingshead/billboard-hot-100/commits',params={'path':f'date/{d}.json','per_page':5},headers=H,timeout=30)
        if r.status_code!=200: print('commit api',d,r.status_code,r.text[:100]); break
        c=r.json(); out.append(dict(chart_date=d,n_commits=len(c),first_commit_utc=c[-1]['commit']['committer']['date'] if c else None,last_commit_utc=c[0]['commit']['committer']['date'] if c else None)); time.sleep(1.2)
    pd.DataFrame(out).to_csv(cp,index=False)
c=pd.read_csv(cp); print(c.tail(12).to_string()); print(len(c))
