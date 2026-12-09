import sys; sys.stdout.reconfigure(encoding="utf-8",errors="replace")
import re,os,time,json,requests,pandas as pd
from bs4 import BeautifulSoup
pd.set_option('display.width',250); pd.set_option('display.max_colwidth',90); pd.set_option('display.max_rows',100)
D=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy\data_ext\probe_billboard"
w=open(os.path.join(D,'wiki_2026_raw.txt'),encoding='utf-8').read()
rows=[]
for m in re.finditer(r'charts/hot-100/(2026-\d\d-\d\d)\|.*?</ref>(<ref>\{\{cite (?:magazine|web)\|url=(https://www\.billboard\.com/[^|}]+).*?\|date=([A-Za-z]+ \d+, \d{4}))?',w):
    rows.append(dict(chart_date=m.group(1),article_url=m.group(3),article_date=m.group(4)))
wk=pd.DataFrame(rows).drop_duplicates('chart_date'); print(len(wk), wk.chart_date.min(), wk.chart_date.max(), 'with article url:',wk.article_url.notna().sum())
wk['art_dow']=pd.to_datetime(wk.article_date).dt.day_name(); wk['lead_days']=(pd.to_datetime(wk.chart_date)-pd.to_datetime(wk.article_date)).dt.days
print('article weekday:',wk.art_dow.value_counts().to_dict()); print('chart_date - article_date days:',wk.lead_days.value_counts().sort_index().to_dict())
print(wk[wk.lead_days!=5].to_string())
wk.to_csv(os.path.join(D,'wiki_2026_number_ones_refs.csv'),index=False)
H={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36'}
os.makedirs(os.path.join(D,'bb_articles'),exist_ok=True)
pick=wk[wk.chart_date.isin(['2026-01-24','2026-02-14','2026-06-13','2026-10-10','2026-10-31','2026-11-07','2026-11-14'])]
out=[]
for _,r in pick.iterrows():
    if not isinstance(r.article_url,str): print('no url',r.chart_date); continue
    p=os.path.join(D,'bb_articles',r.chart_date+'.html')
    if not os.path.exists(p):
        q=requests.get(r.article_url,headers=H,timeout=40); print(r.chart_date,q.status_code,len(q.text)); 
        if q.status_code!=200: continue
        open(p,'w',encoding='utf-8').write(q.text); time.sleep(2)
    h=open(p,encoding='utf-8').read(); s=BeautifulSoup(h,'html.parser')
    pub=s.find('meta',{'property':'article:published_time'}); mod=s.find('meta',{'property':'article:modified_time'})
    body=' '.join(x.get_text(' ',strip=True) for x in s.select('p'))
    sents=[x for x in re.split(r'(?<=[.!?])\s+',body) if re.search(r'million|sold|points',x) and re.search(r'stream|airplay|audience|sold|points',x)]
    out.append(dict(chart_date=r.chart_date,published=pub['content'] if pub else None,modified=mod['content'] if mod else None,title=s.title.get_text()[:90]))
    print('-----',r.chart_date,pub['content'] if pub else None,'|',s.title.get_text()[:100]); 
    for x in sents[:6]: print('    *',x[:330])
o=pd.DataFrame(out); o.to_csv(os.path.join(D,'bb_article_publish_times.csv'),index=False); print(o.to_string())
