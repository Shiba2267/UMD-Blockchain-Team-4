"""When did the market reprice in event 1121443 (training event, week ending 2026-10-08)?"""
import sys, os, glob
import numpy as np
import pandas as pd

ROOT = "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
from backtest import data  # noqa: E402
pd.set_option("display.width", 220, "display.max_columns", 60, "display.float_format", "{:.3f}".format)
m = data.load_markets()
m = m[m.event_id == 1121443][["market_id", "label", "song_key"]]
print(m.to_string(index=False))
ids = m[m.song_key.isin(["nicolekidman|adela", "patientzero|taylorswift"])]
px = data.load_prices(freq="1m", market_ids=list(ids.market_id))
px = px.merge(ids, on="market_id")
for day in ("2026-10-06", "2026-10-07", "2026-10-08"):
    d = px[(px.ts_utc >= pd.Timestamp(day + " 12:00")) & (px.ts_utc <= pd.Timestamp(day + " 21:00"))]
    p = d.pivot_table(index="ts_utc", columns="song_key", values="yes_mid").resample("15min").last()
    print("\n", day, "(15-min last mid, UTC)")
    print(p.to_string())
tp = data.load_tape(taker_only=True, event_ids=[1121443])
tp = tp.merge(ids, on="market_id")
for day in ("2026-10-07", "2026-10-08"):
    d = tp[(tp.ts_utc >= pd.Timestamp(day + " 13:00")) & (tp.ts_utc <= pd.Timestamp(day + " 20:30"))].copy()
    d["h"] = d.ts_utc.dt.floor("30min")
    print("\n tape", day)
    print(d.groupby(["h", "song_key"]).agg(n=("usd", "size"), usd=("usd", "sum"), pmin=("price_yes", "min"),
                                             pmax=("price_yes", "max")).to_string())
# publication log (forward collector) - only read first-seen times, no tokens involved
for f in glob.glob(ROOT + "/data_ext/live/publication_log*.csv"):
    try:
        pl = pd.read_csv(f)
        print("\npublication log", os.path.basename(f), pl.shape, list(pl.columns)[:20])
        print(pl.head(3).to_string())
    except Exception as ex:  # noqa: BLE001
        print("cannot read", f, ex)
