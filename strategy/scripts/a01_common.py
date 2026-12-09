import pandas as pd, numpy as np, re, os
ROOT=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"
D=ROOT+r"\polymarket-history\data"
T=ROOT+r"\strategy\audit\tables_01"
DER=ROOT+r"\strategy\data_ext\derived"
pd.set_option('display.width',220); pd.set_option('display.max_columns',40); pd.set_option('display.max_rows',200); pd.set_option('display.max_colwidth',60)
PH=re.compile(r'^(Song [A-Z0-9]+|[Oo]ther)$')
def load_markets():
    m=pd.read_csv(D+r"\markets.csv",dtype={'yes_token_id':str},encoding='utf-8')
    m['open']=pd.to_datetime(m.open_time_utc); m['close']=pd.to_datetime(m.close_time_utc)
    m['traded']=m.volume_shares>0
    m['is_other']=m.label.str.lower().eq('other')
    m['is_slot']=m.label.str.match(r'^Song [A-Z0-9]+$')
    m['named']=~(m.is_other|m.is_slot)
    return m
def title_date(row):
    t=row['event_title']
    mm=re.search(r'Week of (\w+ \d+)',t) or re.search(r'\((\w+ \d+)\)',t)
    if not mm: return pd.NaT
    wed=pd.Timestamp(row['week_end_date'])
    best=None
    for y in (wed.year-1,wed.year,wed.year+1):
        try: d=pd.Timestamp(f"{mm.group(1)} {y}")
        except Exception: continue
        if best is None or abs((d-wed).days)<abs((best-wed).days): best=d
    return best
def load_prices():
    p=DER+r"\prices_all.parquet"
    if os.path.exists(p): return pd.read_parquet(p)
    fr=[]
    for f in ('billboard_hot100','spotify_global','spotify_us'):
        x=pd.read_csv(D+rf"\prices_{f}.csv",usecols=['timestamp_utc','ts','market_id','yes_price']); x['family']=f; fr.append(x)
    x=pd.concat(fr,ignore_index=True)
    x.to_parquet(p); return x
