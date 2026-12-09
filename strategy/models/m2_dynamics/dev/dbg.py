import sys, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m2_dynamics")
import pandas as pd, numpy as np
pd.set_option("display.width", 280); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 500); pd.set_option("display.max_colwidth", 34)
import model
from backtest import data, pit, grid
mk = data.load_markets()
for a in sys.argv[1:]:
    eid, dk = [int(v) for v in a.split(":")]
    p = model.predict([eid])
    x = p[(p.feed=="fast")&(p.days_known==dk)]
    print("=== event", eid, "dk", dk)
    print(x[["song_key","p_model","p_other","engine","regime","wtd_known","total_p10","total_p50","total_p90","top_unlisted_key","top_unlisted_p","top_unlisted_engine","top_unlisted_p50"]].to_string())
    m = mk[mk.event_id==eid][["label","song_key","tradable_from_utc","won"]]
    print(m.to_string())
    t = x.decision_time_utc.iloc[0] if "decision_time_utc" in x else None
    g = grid.load_grid(); t = g[(g.event_id==eid)&(g.feed=="fast")&(g.days_known==dk)].decision_time_utc.iloc[0]
    w = pit.week_to_date(eid, t, "fast")
    print(w.head(8).to_string())
