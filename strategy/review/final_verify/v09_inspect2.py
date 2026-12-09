import pandas as pd
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60)
S = "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/"
a = pd.read_csv(S + "backtest/out/baseline_audit_section3.csv"); print(a.columns.tolist()); print(a.iloc[:, :14].to_string())
r = pd.read_csv(S + "backtest/out/baseline_audit_section3_rows.csv"); print(r.columns.tolist()); print(r.head(3).to_string())
d = pd.read_parquet(S + "data_ext/spotify/global_daily_song.parquet"); print(d.dtypes.to_string()); print(d.head(3).to_string())
x = pd.read_csv(S + "data_ext/xwalk/market_to_song.csv"); print(x.columns.tolist()); print(x.head(3).to_string())
