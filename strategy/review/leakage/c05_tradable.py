import sys
ROOT = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from backtest import data
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60)
mk = data.load_markets()
p1 = pd.read_parquet(ROOT + "/data_ext/pm/prices_1m/spotify_global.parquet", columns=["market_id","ts_utc","yes_mid"]).dropna()
p10 = pd.read_parquet(ROOT + "/data_ext/pm/prices_10m_all.parquet", columns=["market_id","family","ts_utc","yes_mid"]).dropna()
p10 = p10[p10.family=="spotify_global"]
for p in (p1,p10): p["ts_utc"] = pd.to_datetime(p["ts_utc"], utc=True).dt.tz_localize(None)
x = mk.set_index("market_id")[["event_id","tradable_from_utc","late_listed"]].join(p1.groupby("market_id").ts_utc.min().rename("f1")).join(p10.groupby("market_id").ts_utc.min().rename("f10"))
x["d1_min"] = (x.tradable_from_utc - x.f1).dt.total_seconds()/60
x["d10_min"] = (x.tradable_from_utc - x.f10).dt.total_seconds()/60
print(x[["d1_min","d10_min"]].describe(percentiles=[.01,.05,.5,.95,.99]))
print(x[(x.d1_min.abs()>30)|(x.d10_min.abs()>30)].head(20))
