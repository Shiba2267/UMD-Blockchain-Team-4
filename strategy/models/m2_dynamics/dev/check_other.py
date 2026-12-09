import sys, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m2_dynamics")
import pandas as pd, numpy as np
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 500)
import model
from backtest import data
p = pd.read_parquet(model.Path(model.__file__).parent / "preds.parquet")
ev = data.load_events().set_index("event_id")
x = p[p.feed=="fast"].drop_duplicates(["event_id","days_known"]).pivot(index="event_id", columns="days_known", values="p_other").round(2)
x["rank"] = ev["rank"]; x["fri"] = ev.tracking_week_fri.dt.date; x["other_won"] = ev.other_won
print(x.sort_values("fri").to_string())
oc = p[(p.engine=="off_chart")&(p.feed=="fast")]
print(oc.groupby(["event_id","song_key"]).days_known.agg(["min","max","size"]).to_string())
