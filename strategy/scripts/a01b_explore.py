import pandas as pd, numpy as np, json, glob, os
pd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_rows',400); pd.set_option('display.max_colwidth',70)
R=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\polymarket-history"
m=pd.read_csv(R+r"\data\markets.csv",dtype={'yes_token_id':str})
m['open']=pd.to_datetime(m.open_time_utc); m['close']=pd.to_datetime(m.close_time_utc)
m['real']=m.volume_shares>0
ev=m.groupby('event_id').agg(family=('family','first'),rank=('rank','first'),title=('event_title','first'),wed=('week_end_date','first'),n=('market_id','size'),real=('real','sum'),won=('won','sum'),omin=('open','min'),cmin=('close','min'),cmax=('close','max'),vol=('volume_shares','sum')).sort_values(['family','rank','wed'])
ev['wed_dow']=pd.to_datetime(ev.wed).dt.day_name().str[:3]
ev['open_dow']=ev.omin.dt.day_name().str[:3]; ev['cmin_dow']=ev.cmin.dt.day_name().str[:3]
x=ev[ev.family!='billboard_hot100']
print(x[['family','rank','title','wed','wed_dow','n','real','won','omin','open_dow','cmin','cmin_dow','cmax','vol']].to_string())
print(ev[ev.family=='billboard_hot100'][['rank','title','wed','wed_dow','n','real','won','omin','open_dow','cmin','cmin_dow','vol']].tail(26).to_string())
print(ev.won.value_counts())
# trades cache
fs=glob.glob(R+r"\cache\trades\*.json"); print(len(fs))
t=json.load(open(fs[0])); print(len(t)); print(json.dumps(t[0],indent=0)[:1500])
