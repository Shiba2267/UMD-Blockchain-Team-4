import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_rows',300)
R=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\polymarket-history\data"
m=pd.read_csv(R+r"\markets.csv",dtype={'yes_token_id':str})
print(m.shape); print(m.dtypes); print(m.isna().sum())
m['open']=pd.to_datetime(m.open_time_utc); m['close']=pd.to_datetime(m.close_time_utc)
m['real']=m.volume_shares>0
print(m.groupby(['family','rank']).agg(events=('event_id','nunique'),mk=('market_id','size'),real=('real','sum'),first=('week_end_date','min'),last=('week_end_date','max'),vol=('volume_shares','sum')))
print(m.closed.value_counts(), m.won.value_counts(dropna=False))
# placeholder labels
ph=m[~m.real]
print(ph.label.value_counts().head(40))
print("real labels looking like placeholders:", m[m.real & m.label.str.match(r'^(Song|Other|Artist|Track) ?[A-Z]?$')][['family','rank','week_end_date','label','volume_shares','won']])
print("zero-vol non-placeholder labels:"); print(ph[~ph.label.str.match(r'^Song [A-Z]+$')][['family','rank','week_end_date','label','won','last_yes_price']].head(60))
print(m[m.real].label.sample(40,random_state=1).tolist())
print(m[m.real & (m.artist.isna())][['family','label']].drop_duplicates().head(40))
# event titles
ev=m.groupby('event_id').agg(family=('family','first'),rank=('rank','first'),title=('event_title','first'),slug=('event_slug','first'),wed=('week_end_date','first'),n=('market_id','size'),real=('real','sum'),won=('won','sum'),closed=('closed','min'),omin=('open','min'),omax=('open','max'),cmin=('close','min'),cmax=('close','max'),vol=('volume_shares','sum')).sort_values(['family','rank','wed'])
print(ev.to_string())
