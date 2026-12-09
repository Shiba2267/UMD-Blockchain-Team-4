import sys; sys.path.insert(0, "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/review/final_verify")
from vlib import *
import pickle
res = pickle.load(open(S + "review/final_verify/_train_x.pkl", "rb"))
def p_exact(a, n=4_000_000):
    return signflip(a, n=n, seed=7)
for mod, name, f in [("baseline_rank_rule", "pooled", lambda d: d), ("m3_market_blend", "rank1", lambda d: d[d["rank"] == 1]), ("m3_market_blend", "ex_wk_1008", lambda d: d[d.week_key != "2026-10-08"]), ("m3_market_blend", "fast", lambda d: d[d.feed == "fast"]), ("m3_market_blend", "pooled", lambda d: d)]:
    x = res[mod]; d = f(x[x.coherent]); a = d.groupby("week_key").d.sum().to_numpy()
    print(mod, name, "sign-flip p (4M draws):", p_exact(a), " harness floor 1/4001 =", 1 / 4001)
t = tape(); w = t[(t.market_id == 972970) & t.is_taker & (t.ts_utc >= "2025-12-25 20:15") & (t.ts_utc < "2025-12-25 21:15")]
w = w[((w.side == "BUY") & (w.outcome == "Yes")) | ((w.side == "SELL") & (w.outcome == "No"))]
print("Last Christmas window yes-adding taker fills:", len(w), "usd", round((w.price_yes * w.size_shares).sum(), 2), "price min/max", w.price_yes.min(), w.price_yes.max(), "first", w.ts_utc.min(), "25% x flow below 0.705:", round(0.25 * (w[w.price_yes < 0.705].price_yes * w[w.price_yes < 0.705].size_shares).sum(), 2))
