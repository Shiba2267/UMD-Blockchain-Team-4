import sys, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m2_dynamics")
import pandas as pd, numpy as np
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 500)
import model
from backtest import data, pit
p = pd.read_parquet(model.Path(model.__file__).parent / "preds.parquet")
ev = data.load_events().set_index("event_id")
# realised weekly totals (stream facts) for listed songs, complete weeks only
h = pit.daily_history(pd.Timestamp("2026-11-14 12:00"), "fast")
h = h[h.streams.notna()]
tot = h.groupby(["week_end_thursday","song_key"]).streams.agg(["sum","size"]).reset_index()
tot = tot[tot["size"]==7].rename(columns={"sum":"real_total","week_end_thursday":"week_key"})
x = p.merge(tot[["week_key","song_key","real_total"]], on=["week_key","song_key"], how="left")
x["has"] = x.real_total.notna()
x["in80"] = (x.real_total>=x.total_p10)&(x.real_total<=x.total_p90)
x["ale"] = np.abs(np.log(x.real_total/x.total_p50))
x["below"] = x.real_total<x.total_p10; x["above"] = x.real_total>x.total_p90
print(x.groupby("engine").agg(n=("has","size"), has=("has","mean")))
y = x[x.has]
print(y.groupby(["feed","engine"]).agg(n=("in80","size"), cov80=("in80","mean"), below=("below","mean"), above=("above","mean"), med_abs_log_err=("ale","median")).round(3))
print(y.groupby(["engine","days_known"]).agg(n=("in80","size"), cov80=("in80","mean"), below=("below","mean"), above=("above","mean"), med_abs_log_err=("ale","median")).round(3).to_string())
print(y.groupby(["regime"]).agg(n=("in80","size"), cov80=("in80","mean"), below=("below","mean"), above=("above","mean"), med_abs_log_err=("ale","median")).round(3).to_string())
print(p.groupby(["feed","days_known"]).p_other.mean().unstack(0).round(3))
print(p.p_model.describe())
