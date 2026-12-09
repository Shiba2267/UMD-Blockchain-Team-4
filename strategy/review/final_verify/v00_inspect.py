import pandas as pd, glob, os
pd.set_option("display.width",250); pd.set_option("display.max_columns",80)
S="C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/"
def show(p,n=2):
    df=pd.read_parquet(S+p) if p.endswith("parquet") else pd.read_csv(S+p)
    print("\n==",p,df.shape); print(df.dtypes.to_string()); print(df.head(n).to_string())
    return df
em=show("data_ext/pm/event_master.csv")
print(em.groupby(["family","rank","is_holdout","status"]).size())
show("data_ext/pm/market_master.csv")
show("data_ext/pm/tape_all_roles.parquet")
show("data_ext/pm/prices_10m_all.parquet")
print(os.listdir(S+"data_ext/pm/prices_1m"))
show("data_ext/pm/resolutions.csv")
g=show("backtest/out/decision_grid.parquet")
for m in ["m1_projection","m2_dynamics","m3_market_blend","baseline_mid","baseline_rank_rule"]:
    show(f"models/{m}/preds.parquet")
    print(os.listdir(S+f"models/{m}/preds_variants"))
show("report/holdout/preds_m3_market_blend_base.parquet")
show("backtest/out/decision_grid_HOLDOUT.parquet")
c=show("backtest/out/comparisons_log.csv")
print(c.groupby(["harness_version","holdout_run","timing"]).size())
