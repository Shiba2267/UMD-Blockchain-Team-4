import sys, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m2_dynamics")
import pandas as pd, numpy as np
pd.set_option("display.width", 280); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 500); pd.set_option("display.max_colwidth", 34)
import model
from backtest import data, pit, grid
mk = data.load_markets(); g = grid.load_grid()
p = pd.read_parquet(model.Path(model.__file__).parent / "preds.parquet")
for a in sys.argv[1:]:
    eid, dk = [int(v) for v in a.split(":")]
    x = p[(p.event_id==eid)&(p.feed=="fast")&(p.days_known==dk)]
    print("=== event", eid, "dk", dk, "rank", x["rank"].iloc[0])
    print(x[["song_key","p_model","engine","regime","wtd_known","total_p50"]].sort_values("p_model", ascending=False).head(4).to_string())
    print(x[["p_other","top_unlisted_key","top_unlisted_p","top_unlisted_engine","top_unlisted_p50"]].head(1).to_string())
    m = mk[mk.event_id==eid]
    print("late listed:", m.loc[m.tradable_from_utc > m.tradable_from_utc.min()+pd.Timedelta(hours=12), ["label","tradable_from_utc","won"]].to_string())
    print("winner:", m.loc[m.won==True, ["label","tradable_from_utc"]].to_string())
