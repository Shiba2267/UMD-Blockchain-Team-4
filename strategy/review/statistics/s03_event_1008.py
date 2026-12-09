"""Look at the highest-leverage week (week_key 2026-10-08) and per-event leverage of ll diff and pnl."""
import sys
import numpy as np
import pandas as pd

ROOT = "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
from backtest import data, pit  # noqa: E402
OUT = ROOT + "/review/statistics/out/"
pd.set_option("display.width", 220, "display.max_columns", 60, "display.float_format", "{:.3f}".format)
ev = data.load_events()
e = ev[ev.week_key == pd.Timestamp("2026-10-08")]
print(e[["event_id", "rank", "event_title", "title_date", "winner_label", "other_won", "taker_usd", "n_named_markets",
         "resolution_time_utc", "first_price_time_utc"]].to_string(index=False))
sc = {k: pd.read_parquet(OUT + f"scored_{k}.parquet") for k in ("m1", "m2", "m3")}
for eid in e.event_id:
    x = sc["m3"][(sc["m3"].event_id == eid)]
    w = x[x.won]
    print("\nevent", eid, "winner rows (mid, exec, sum_mid, coherent) by feed/days_known, with p_model of m1/m2/m3")
    t = w[["feed", "days_known", "label", "mid", "exec_yes_buy", "exec_yes_buy_source", "cap_yes_buy_usd", "sum_mid_listed",
           "coherent", "p_model"]].rename(columns={"p_model": "p_m3"})
    for k in ("m1", "m2"):
        y = sc[k][(sc[k].event_id == eid) & sc[k].won][["feed", "days_known", "p_model"]].rename(columns={"p_model": "p_" + k})
        t = t.merge(y, on=["feed", "days_known"])
    print(t.sort_values(["feed", "days_known"]).to_string(index=False))
    # favourite each day
    f = x.sort_values("mid", ascending=False).groupby(["feed", "days_known"]).head(2)
    print(f[["feed", "days_known", "label", "mid", "won", "p_model", "d"]].sort_values(["feed", "days_known"]).to_string(index=False))
    # streams: week-to-date at last kworb decision
    last = x[(x.feed == "kworb") & (x.days_known == 6)]["decision_time_utc"].iloc[0]
    wt = pit.week_to_date(int(eid), last, "kworb")
    print(wt.sort_values("wtd_streams", ascending=False).head(6)[["song_key", "is_listed", "n_days_known", "n_present",
          "n_approx", "n_missing_unknown", "wtd_streams", "complete"]].to_string(index=False))

# per-event leverage on coherent ll diff
print("\n== per-event coherent ll-diff sums: top 4 negative / positive per model+feed, and total")
for k, s in sc.items():
    for feed in ("fast", "kworb"):
        d = s[(s.feed == feed) & s.coherent].groupby("event_id")["d"].sum().sort_values()
        print(k, feed, "total", round(d.sum(), 2), "| most negative", d.head(4).round(2).to_dict(), "| most positive",
              d.tail(3).round(2).to_dict())
