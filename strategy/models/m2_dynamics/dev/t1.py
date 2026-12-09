import sys, time; sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m2_dynamics")
import pandas as pd, numpy as np
pd.set_option("display.width", 280); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 500); pd.set_option("display.max_colwidth", 30)
import model
ids = [int(a) for a in sys.argv[1:]]
t=time.time(); p = model.predict(ids); print("sec", time.time()-t)
cols = ["event_id","feed","days_known","song_key","p_model","p_other","engine","regime","wtd_known","total_p10","total_p50","total_p90","n_pool_weeks"]
x = p[(p.feed=="fast")]
print(x[cols].to_string())
print(p.groupby(["event_id","feed","days_known"]).apply(lambda d: d.p_model.sum()+d.p_other.iloc[0]).describe())
