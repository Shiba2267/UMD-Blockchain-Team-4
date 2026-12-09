"""G01 refresh verification: coverage numbers for the pm README. Coverage only; no price-vs-outcome analysis."""
import sys
from g01_lib import *
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250)
E = pd.read_csv(PM / "event_master.csv")
M = pd.read_parquet(PM / "markets_all.parquet")
P = pd.read_parquet(PM / "prices_10m_all.parquet", columns=["market_id", "event_id", "family", "ts", "ts_utc"])
A = pd.read_parquet(PM / "tape_all_roles.parquet", columns=["event_id", "family", "ts_utc", "is_taker", "usd", "tx_hash", "is_holdout"])
R = pd.read_csv(PM / "resolutions.csv", low_memory=False)
print("events", len(E), E.status.value_counts().to_dict())
g = E[E.family == "spotify_global"]
print("spotify_global by status:", g.status.value_counts().to_dict(), "| by rank:", g.groupby(["rank", "status"]).size().to_dict())
H = E[E.is_holdout]
hw = H[(H.status == "resolved") & H.winner_label.notna()]
print("holdout events", len(H), "| resolved", int((H.status == "resolved").sum()), "| open", int((H.status == "open").sum()), "| resolved with winner_label", len(hw),
      "| spotify_global holdout resolved with winner_label", int((hw.family == "spotify_global").sum()), "of", int((H.family == "spotify_global").sum()))
print("holdout taker USD", round(E[E.is_holdout].taker_usd.sum()), "| holdout title dates", sorted(H.title_date.unique()))
print("prices max ts_utc", P.ts_utc.max(), "| by family", P.groupby("family").ts_utc.max().astype(str).to_dict(), "| rows", len(P), "| markets", P.market_id.nunique())
print("tape max ts_utc", A.ts_utc.max(), "| by family", A.groupby("family").ts_utc.max().astype(str).to_dict(), "| rows", len(A), "| tx", A.tx_hash.nunique(),
      "| taker USD", round(A[A.is_taker].usd.sum()), "| all USD", round(A.usd.sum()))
print("markets", len(M), "named", int(M.is_named.sum()), "ph", int(M.is_placeholder.sum()), "other", int(M.is_other.sum()))
print("open events:"); print(E[E.status == "open"][["event_id", "family", "rank", "title_date", "tracking_week_fri", "tracking_week_thu", "open_time_utc", "first_price_time_utc", "n_named_markets", "n_named_with_prices", "taker_usd", "last_trade_time_utc", "tape_final"]].to_string())
new = E[E.title_date >= "2026-12-04"]
print("Dec 4+ events:"); print(new[["event_id", "family", "rank", "title_date", "status", "resolution_time_utc", "late_resolution_flag", "other_won", "fee_flag", "n_named_markets", "n_fill_rows", "tape_final", "tape_fetched_at_utc"]].to_string())
print("flags: fee_flag", int(E.fee_flag.sum()), "non-stub", int(E[~E.status.str.startswith("stub")].fee_flag.sum()), "| late_resolution", int((E.late_resolution_flag == True).sum()),
      "| open_after_day4", int((E.open_after_day4 == True).sum()), "| open_after_week_end", int((E.open_after_week_end == True).sum()))
print("late_resolution events:"); print(E[E.late_resolution_flag == True][["event_id", "family", "rank", "title_date", "resolution_time_utc", "res_hours_after_week_end"]].to_string())
print("resolved events with tape_final False:", int(((E.status == "resolved") & (E.tape_final == False)).sum()))
print("resolutions rows", len(R), "with row", int(R.has_resolution_row.sum()), "| holdout resolved events with oracle ts", int(E[E.is_holdout & (E.status == "resolved")].winner_oracle_last_update_utc.notna().sum()))
x = R[R.has_resolution_row & R.closed & R.is_named]
print("close_minus_last_update_s median", x.close_minus_last_update_s.median(), "max", x.close_minus_last_update_s.max())
# raw cache finality for closed markets
nf = 0
for r in M[M.is_named & M.closed].itertuples():
    f = RAW / "prices_10m" / f"{r.market_id}.json"
    if f.exists() and not rjson(f).get("final"): nf += 1
print("closed named markets whose own 10m pull is not final:", nf)
AV = pd.read_csv(PM / "prices_1m" / "availability_by_market.csv")
print("1m: markets with points", int((AV.n_points_1m.fillna(0) > 0).sum()), "| not final", int((AV.final == False).sum()), "| closed but not final", int(((AV.final == False) & AV.closed).sum()),
      "| windows", int(AV.n_windows.sum()), "non200", int((AV.n_windows - AV.n_windows_http200).sum()))
AV["td"] = AV.title_date.astype(str).str[:10]
print(AV[AV.td >= "2026-10-30"].groupby(["td", "closed"]).share_gaps_le_90s.median().round(3).to_string())
for fam in ("spotify_global", "spotify_us", "billboard_hot100"):
    d = pd.read_parquet(PM / "prices_1m" / f"{fam}.parquet", columns=["market_id", "ts_utc"])
    print(fam, "1m rows", len(d), "markets", d.market_id.nunique(), "max", d.ts_utc.max())
