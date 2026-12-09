import sys, glob
ROOT = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from backtest import data
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60)
hold = data.holdout_event_ids()
fs = sorted(glob.glob(ROOT + "/data_ext/live/books/*.parquet")); print("book files:", [f[-18:] for f in fs])
b = pd.read_parquet(fs[0], columns=None)
cols = b.columns.tolist(); print([c for c in cols if "event" in c or "family" in c or c in ("ts_utc","token_id","spread","mid_book")])
ec = [c for c in cols if "event_id" in c]
if ec:
    n = 0; tot = 0; tok_h = set(); tok = set()
    for f in fs:
        x = pd.read_parquet(f, columns=[ec[0], "token_id"])
        h = pd.to_numeric(x[ec[0]], errors="coerce").isin(hold)
        n += int(h.sum()); tot += len(x); tok_h |= set(x.token_id[h]); tok |= set(x.token_id)
    print("book snapshot rows:", tot, " rows of SEALED spotify_global holdout events:", n, " tokens:", len(tok_h), "of", len(tok))
st = pd.read_csv(ROOT + "/backtest/out/spread_table.csv"); print(st[["price_level","n_tokens","half_spread","half_spread_basis"]].to_string())
g = pd.read_parquet(ROOT + "/backtest/out/decision_grid.parquet")
print("grid rows priced with the fallback half spread (Yes buy):", int((g.exec_yes_buy_source=="no_tape_fill").sum()), "of", len(g))
# trades placed on kworb decisions where the Wayback capture shows kworb had not printed the day yet
late = [(250298, 2), (816039, 1), (816056, 1), (1325775, 3), (1325776, 3)]
tf = {"m1": ROOT+"/models/m1_projection/out/trades_exec_0.05.csv", "m2": ROOT+"/models/m2_dynamics/out/trades_exec_05.csv", "rank": ROOT+"/backtest/out/baseline_rank_rule_trades.csv"}
T = {k: pd.read_csv(f) for k, f in tf.items()}
m3 = pd.read_csv(ROOT+"/models/m3_market_blend/trades_all_runs.csv"); T["m3"] = m3[(m3.trigger=="exec")&(m3.threshold==0.05)]
for k, t in T.items():
    x = t[(t.feed=="kworb") & pd.Series([(e, d) in late for e, d in zip(t.event_id, t.days_known)], index=t.index)]
    print(k, "kworb trades on those decisions:", len(x), x[["event_id","label","days_known","price","won","pnl_usd"]].to_dict("records"))
print("grid kworb decisions affected:", g[(g.feed=="kworb") & pd.Series([(e, d) in late for e, d in zip(g.event_id, g.days_known)], index=g.index)].drop_duplicates(["event_id","days_known"])[["event_id","days_known","decision_time_utc","coherent"]].to_dict("records"))
