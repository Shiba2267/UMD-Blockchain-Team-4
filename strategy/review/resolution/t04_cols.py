import pandas as pd
R = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m1_projection/results/"
ts = pd.read_csv(R + "trade_summary_all.csv"); pm = pd.read_csv(R + "prob_metrics_all.csv")
print(list(ts.columns)); print(sorted(ts.segment.unique())); print(list(pm.columns)); print(pm["slice"].unique()); print(pm.rows.unique(), pm.feed.unique())
print(pd.read_csv(R + "evaluate_calls.csv").tail(3).to_string())
