import sys; sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
import pandas as pd, numpy as np
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 400); pd.set_option("display.max_colwidth", 60)
from backtest import data, pit, grid
cal = data.ROOT/"data_ext"/"calendar"
c = pd.read_csv(cal/"catalysts.csv")
print(c.type.value_counts())
print(c[["date","type","name","artists_affected","songs_affected","first_listed_snapshot","date_quality"]].sample(25, random_state=1).to_string())
print(c.first_listed_snapshot.isna().groupby(c.type).mean())
r = pd.read_csv(cal/"releases.csv")
mk = data.load_markets()
keys = set(mk.song_key.dropna())
print(len(keys), len(keys & set(r.key)), len(keys & set(r.canonical_key)))
print(sorted(keys - set(r.key))[:30])
print(r.is_catalog.value_counts())
g = grid.load_grid()
print(g.song_key.isna().sum(), g.duplicated(["event_id","feed","days_known","song_key"]).sum())
import inspect; print(inspect.signature(grid.load_grid))
print(g.tradable.all(), g.mid.isna().sum())
