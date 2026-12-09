import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_rows',200); pd.set_option('display.max_colwidth',70)
D='polymarket-history/data/'
m=pd.read_csv(D+'markets.csv',parse_dates=['open_time_utc','close_time_utc'])
mm=m[m.volume_shares>0]
ev=mm.groupby(['family','rank','event_id','event_title','week_end_date']).agg(n=('won','size'),w=('won','sum'),closed=('closed','min'),op=('open_time_utc','min'),opmax=('open_time_utc','max'),cl_min=('close_time_utc','min'),cl_max=('close_time_utc','max'),vol=('volume_shares','sum')).reset_index()
wc=mm[mm.won==1].groupby('event_id').close_time_utc.min().rename('win_close'); ev=ev.join(wc,on='event_id')
print(ev[(ev.w==0)].to_string())
# placeholders won?
print('placeholder winners', m[(m.volume_shares==0)&(m.won==1)][['family','rank','event_title','label']].to_string())
for f in ['spotify_global','spotify_us','billboard_hot100']:
    e=ev[(ev.family==f)&(ev['rank']==1)].sort_values('week_end_date')
    print(e[['event_title','week_end_date','op','cl_min','win_close','cl_max','vol']].iloc[[0,1,10,20,30,-3,-2]].to_string())
    e=e[e.closed==1]
    print(f,'open dow',e.op.dt.day_name().value_counts().to_dict(),'open hr',e.op.dt.hour.value_counts().head(4).to_dict())
    print(f,'winclose dow',e.win_close.dt.day_name().value_counts().to_dict(),'hr',e.win_close.dt.hour.value_counts().head(5).to_dict())
    print(f,'days open->winclose',((e.win_close-e.op).dt.total_seconds()/86400).describe().round(2).to_dict())
    print(f,'win_close - week_end_date(00:00) days',((e.win_close-pd.to_datetime(e.week_end_date)).dt.total_seconds()/86400).describe().round(2).to_dict())
