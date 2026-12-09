import pandas as pd
m=pd.read_csv(r"polymarket-history/data/markets.csv")
m=m[m.volume_shares>0]
w=m[m.won==1][['family','rank','week_end_date','song','artist','label']]
pd.set_option('display.width',250,'display.max_rows',300)
print(w[w['rank']==1].sort_values(['family','week_end_date']).to_string())
s=pd.read_csv(r"YoutubeSpotify-data/spotify_daily.csv",parse_dates=['date'])
print(s.columns.tolist()); print(s.date.min(),s.date.max())
