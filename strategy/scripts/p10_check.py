import pandas as pd, re
s=pd.read_csv(r"YoutubeSpotify-data/spotify_daily.csv",parse_dates=['date'])
s['wk_end']=s.date+pd.to_timedelta((3-s.date.dt.dayofweek)%7,unit='D')
for we in ['2025-12-11','2026-05-07','2025-12-25','2025-12-18']:
    g=s[s.wk_end==we].groupby('title').agg(streams=('streams','sum'),days=('date','nunique'),src=('streams_source',lambda x:','.join(sorted(set(x))))).sort_values('streams',ascending=False).head(4)
    print(we); print(g.to_string().encode('ascii','replace').decode())
print(s[(s.date=='2025-11-30')].sort_values('rank').head(4)[['rank','official_rank','title','streams','streams_source']].to_string())
print(s[s.title.str.contains('Fate of Ophelia')&(s.date>='2025-11-27')&(s.date<='2025-12-12')][['date','rank','streams','streams_source']].to_string())
