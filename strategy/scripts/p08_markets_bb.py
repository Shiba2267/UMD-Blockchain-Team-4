import pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_colwidth',70); pd.set_option('display.max_rows',200)
m=pd.read_csv(r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\polymarket-history\data\markets.csv")
b=m[m.family=='billboard_hot100']
print(b.shape, b.columns.tolist())
e=b.groupby(['event_id','event_title','event_slug','rank','week_end_date']).agg(n=('market_id','size'),nreal=('volume_shares',lambda s:(s>0).sum()),open=('open_time_utc','min'),close_min=('close_time_utc','min'),close_max=('close_time_utc','max'),closed=('closed','min'),wins=('won','sum'),vol=('volume_shares','sum')).reset_index().sort_values('week_end_date')
print(e.drop(columns=['event_id']).to_string())
w=b[b.won==1][['week_end_date','rank','label','close_time_utc','volume_shares']].sort_values(['week_end_date','rank'])
print(w.to_string())
