import sys, pandas as pd
ROOT = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
m, e, f, k = sys.argv[1:5]
a = pd.read_parquet(f"{ROOT}/review/leakage/out/perturb_{m}_{e}_{f}_{k}_control.parquet")
b = pd.read_parquet(f"{ROOT}/review/leakage/out/perturb_{m}_{e}_{f}_{k}_perturb.parquet")
x = a.merge(b, on=["event_id","market_id","feed","days_known"], how="outer", suffixes=("_ctl","_pert"))
x["d"] = x.p_model_pert - x.p_model_ctl
print(x.to_string())
