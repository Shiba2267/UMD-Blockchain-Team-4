import pandas as pd
B = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/review/before/"
t = pd.read_csv(B + "backtest_out/baseline_rank_rule_quote_trades.csv"); print(list(t.columns)); print(len(t))
print(t[t.market_id == 5219996].to_string())
s = pd.read_csv(B + "backtest_out/baseline_rank_rule_quote_trade_summary.csv"); print(list(s.columns)); print(s.head(6).to_string())
print(pd.read_csv(B + "backtest_out/spread_table.csv").to_string())
import os
for m in ("m1_projection", "m2_dynamics", "m3_market_blend"):
    for r, d, f in os.walk(B + m):
        print(r.replace(B, ""), f)
