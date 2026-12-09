import sys; sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m1_projection")
import pandas as pd, numpy as np
pd.set_option("display.width",250); pd.set_option("display.max_columns",60); pd.set_option("display.max_rows",300)
from backtest import data
import model as M
raw = pd.read_parquet(M.RAW_TRAIN_PATH)
print(raw.basis.value_counts(dropna=False)); print(raw.cls.value_counts(dropna=False))
print((raw.k_eff != raw.days_known).sum())
dt = M._decision_table(raw)
dt["pw"] = [max(p[w],1e-4) for p,w in zip(dt.p, dt.w)]
dt["other"] = [w==len(p)-1 for p,w in zip(dt.p, dt.w)]
dt["ll"] = -np.log(dt.pw)
print(dt.groupby(["feed","days_known"]).agg(n=("ll","size"), ll=("ll","mean"), pw=("pw","median"), other=("other","sum")).round(3).to_string())
for tau in M.TAU_GRID:
    print(tau, round(-np.mean([np.log(M._temper(p,tau)[w]) for p,w in zip(dt.p, dt.w)]),4))
print(dt.sort_values("ll",ascending=False).head(25)[["event_id","feed","days_known","pw","other","ll"]].to_string())
