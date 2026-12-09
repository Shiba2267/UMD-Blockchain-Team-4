import sys
ROOT = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from backtest import data
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 400)
r = pd.read_csv(ROOT + "/backtest/out/baseline_audit_section3_rows.csv")
print(r.columns.tolist())
mk = data.load_markets(); p10 = data.load_prices("10m"); p1 = data.load_prices("1m")
a = r[(r.k==1) & (r.lag=="D+1 15:00") & r.coh].copy()
a["decision_time_utc"] = pd.to_datetime(a.decision_time_utc)
J = pd.read_csv(ROOT + "/review/leakage/out/day_jumps.csv")
rows = []
for x in a.itertuples():
    m = mk[(mk.event_id==x.event_id) & (mk.song_key==x.lead)]
    if m.empty: continue
    mid = int(m.market_id.iloc[0])
    s = p1[p1.market_id==mid].set_index("ts_utc").yes_mid.sort_index()
    def at(t):
        v = s[:t]; return float(v.iloc[-1]) if len(v) else np.nan
    t = x.decision_time_utc; day = t.normalize()
    j = J[(J.event_id==x.event_id)&(J.days_known==1)].iloc[0]
    rows.append(dict(event_id=x.event_id, week=x.week_key, lead=x.lead[:28], lead_is_fav=x.lead_is_fav, won=x.won, p_1200=at(day+pd.Timedelta(hours=12)), p_1400=at(day+pd.Timedelta(hours=14)),
                     p_1430=at(day+pd.Timedelta(hours=14,minutes=30)), p_1500=x.p_lead, p_1700=at(day+pd.Timedelta(hours=17)), p_2000=at(day+pd.Timedelta(hours=20)),
                     day_jump=round(j.jump,3), jump_time=j.jump_hhmm))
A = pd.DataFrame(rows)
print(A.to_string())
for c in ("p_1200","p_1400","p_1430","p_1500","p_1700","p_2000"):
    print(c, "n=%d mean price=%.3f edge(won-price)=%+.3f" % (A[c].notna().sum(), A[c].mean(), (A.won - A[c]).mean()))
print("contribution to the +18.7c by lead_is_fav:"); print(A.assign(e=A.won-A.p_1500).groupby("lead_is_fav").e.agg(["size","sum","mean"]))
