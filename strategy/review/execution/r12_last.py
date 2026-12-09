from common import *
X = pd.read_parquet(HERE + "out_trades_recomputed.parquet")
print("all coherent:", bool(X.coherent.all()), " n trades", len(X), " distinct positions", len(X.drop_duplicates(["feed","event_id","market_id","decision_time_utc"])))
print("fee>0 on non-flag events:", int(((X.fee_usd > 0) & ~X.fee_flag.astype(bool)).sum()), " fee==0 on flag events:", int(((X.fee_usd == 0) & X.fee_flag.astype(bool)).sum()))
print("max fee per share c:", round(100 * X.fee_per_share.max(), 3), " total fees USD / total cost:", round(X.fee_usd.sum() / X.cost_usd.sum(), 5))
ev = events(); print("event 1242680/1242681 fee_flag:", ev[ev.event_id.isin([1242680, 1242681])].fee_flag.tolist(), " 1289315/6 flag:", ev[ev.event_id.isin([1289315, 1289316])].fee_flag.tolist())
