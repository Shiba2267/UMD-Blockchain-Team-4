import sys, time
sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
import pandas as pd, numpy as np
pd.set_option("display.width", 280); pd.set_option("display.max_columns", 60)
from backtest import data, grid, pit, baselines
from backtest.evaluate import evaluate, Rule, format_report
t = time.time()
st = grid.spread_table(force=True); print(st.drop(columns=["books_used"]).round(4).to_string())
g = grid.build_grid(timing="base"); print("grid", len(g), time.time() - t)
print(g.groupby("exec_yes_buy_source").size().to_dict(), "prior both sides:", ((g.n_taker_buy_prior24h>0)&(g.n_taker_sell_prior24h>0)).sum(), "coherent&prior:", (g.coherent&(g.n_taker_buy_prior24h>0)&(g.n_taker_sell_prior24h>0)).sum(), "coherent", g.coherent.sum())
j = grid.day_jumps(force=True); print("jumps", len(j), (j.jump>=0.1).sum(), time.time() - t)
old = pd.read_parquet(r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/review/before/backtest_out/decision_grid.parquet")
m = g.merge(old, on=["event_id","market_id","feed","days_known"], suffixes=("","_o"))
print("rows new/old/both", len(g), len(old), len(m), "mid diff max", (m.mid-m.mid_o).abs().max(), "coh diff", (m.coherent!=m.coherent_o).sum(), "vwap diff", (m.exec_yes_buy[m.exec_yes_buy_source=="tape"]-m.exec_yes_buy_o[m.exec_yes_buy_source=="tape"]).abs().max())
rr = pd.read_parquet(r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/review/before/baseline_rank_rule/preds.parquet")
for rn, rule in baselines.reference_rules().items():
    r = evaluate(rr, rule, model_name="x", grid=g, log=False)
    print("==", rn); print(format_report(r, max_rows=14))
print(r["later_mid"].to_string()); print(time.time() - t)
