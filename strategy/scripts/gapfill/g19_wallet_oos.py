"""G19 - out-of-sample CHECK DATA for the candidate wallets of report 03 (no network, no PnL, no price-vs-outcome analysis).
In-sample = the 182-event tape report 03 used (polymarket-history/cache/trades, last fill 2026-11-09).
Out-of-sample fills = fills of candidate wallets in pm/tape_all_roles.parquet that are NOT in that tape.
Outputs: pm/wallet_followup_oos.csv (the fills), pm/wallet_followup_oos_counts.csv (one row per candidate wallet, zeros included).
Usage: python g19_wallet_oos.py"""
import sys
from g01_lib import *
sys.stdout.reconfigure(encoding="utf-8")
A = pd.read_parquet(PM / "tape_all_roles.parquet")
L = pd.read_csv(ST / "data_ext" / "03_wallet_leaderboard.csv")
insample_events = {int(p.stem) for p in (OLD / "cache" / "trades").glob("*.json")}
cut = int(A[A.event_id.isin(insample_events)].ts.max())
print("in-sample events", len(insample_events), "| in-sample tape last fill", utc_str(cut))
PRIMARY = ["KimchiCapital", "macrosteaks"]                                    # report 03 sec.5 / audit 00 sec.4 item 5
TABLE = ["mistreciberatit", "shovelingdigging", "ageg43oiklbd", "kokoroko", "chaosj88", "gmgmgmgmg"]   # rest of report 03's table
L["candidate_tier"] = np.where(L.name.isin(PRIMARY), "1_primary", np.where(L.name.isin(TABLE), "2_report03_table", np.where(L.events >= 20, "3_events20plus", "")))
C = L[L.candidate_tier != ""].copy()
print("candidates by tier", C.candidate_tier.value_counts().sort_index().to_dict(), "| names found", sorted(C[C.candidate_tier < "3"].name))
C = C.rename(columns={"name": "leaderboard_name", "usd": "insample_usd", "fills": "insample_fills", "events": "insample_events", "last": "insample_last_fill_utc"})
oos = A[~A.event_id.isin(insample_events)].copy()
oos["oos_basis"] = np.where(oos.ts > cut, "after_insample_cutoff", "before_cutoff_but_event_not_in_insample_tape")
print("fills outside the in-sample tape", len(oos), oos.oos_basis.value_counts().to_dict(), "| events", oos.event_id.nunique(), "| wallets", oos.wallet.nunique())
F = oos.merge(C[["wallet", "leaderboard_name", "candidate_tier", "insample_events", "insample_fills", "insample_usd"]], on="wallet", how="inner")
F["role"] = np.where(F.is_taker, "taker", "maker")
F["after_2026_11_09"] = F.ts_utc >= pd.Timestamp("2026-11-10")
cols = ["candidate_tier", "leaderboard_name", "wallet", "event_id", "family", "rank", "title_date", "tracking_week_thu", "is_holdout", "market_id", "label", "ts", "ts_utc", "trade_date",
        "tx_hash", "side", "outcome", "size_shares", "price_token", "price_yes", "usd", "yes_dir", "role", "is_taker", "taker_flag_quality", "contested", "fees_enabled",
        "oos_basis", "after_2026_11_09", "insample_events", "insample_fills", "insample_usd", "source"]
F = F[cols].sort_values(["candidate_tier", "leaderboard_name", "ts"])
F.to_csv(PM / "wallet_followup_oos.csv", index=False, encoding="utf-8", date_format="%Y-%m-%d %H:%M:%S")
g = F.groupby("wallet")
K = pd.DataFrame({"oos_fill_rows": g.size(), "oos_taker_fills": g.is_taker.sum(), "oos_maker_fills": g.is_taker.apply(lambda s: (~s).sum()), "oos_events": g.event_id.nunique(),
                  "oos_holdout_events": F[F.is_holdout].groupby("wallet").event_id.nunique(), "oos_markets": g.market_id.nunique(), "oos_usd": g.usd.sum().round(2),
                  "oos_contested_fill_rows": g.contested.sum(), "oos_contested_usd": F[F.contested].groupby("wallet").usd.sum().round(2),
                  "oos_fills_after_2026_11_09": g.after_2026_11_09.sum(), "oos_first_fill_utc": g.ts_utc.min(), "oos_last_fill_utc": g.ts_utc.max()})
for fam in ("spotify_global", "spotify_us", "billboard_hot100"): K["oos_fills_" + fam] = F[F.family == fam].groupby("wallet").size()
K = C[["candidate_tier", "leaderboard_name", "wallet", "insample_events", "insample_fills", "insample_usd", "insample_last_fill_utc"]].merge(K, left_on="wallet", right_index=True, how="left")
num = [c for c in K.columns if c.startswith("oos_") and not c.endswith("_utc")]
K[num] = K[num].fillna(0); K["active_oos"] = K.oos_fill_rows > 0
K["source"] = "pm/tape_all_roles.parquet x 03_wallet_leaderboard.csv"; K["note"] = "counts only; no PnL computed (holdout)"
K = K.sort_values(["candidate_tier", "oos_usd"], ascending=[True, False])
K.to_csv(PM / "wallet_followup_oos_counts.csv", index=False, encoding="utf-8")
print("wallet_followup_oos.csv", F.shape, "| wallets with OOS fills", F.wallet.nunique(), "of", len(C), "| events", F.event_id.nunique(), "| holdout-event rows", int(F.is_holdout.sum()))
print(F.groupby("candidate_tier").agg(wallets=("wallet", "nunique"), rows=("wallet", "size"), taker=("is_taker", "sum"), usd=("usd", "sum"), events=("event_id", "nunique")).round(0).to_string())
pd.set_option("display.width", 250)
print(K[K.candidate_tier < "3"][["candidate_tier", "leaderboard_name", "insample_events", "oos_fill_rows", "oos_taker_fills", "oos_events", "oos_holdout_events", "oos_usd", "oos_contested_usd", "oos_first_fill_utc", "oos_last_fill_utc"]].to_string())
print("tier-3 wallets active OOS:", int(K[(K.candidate_tier == "3_events20plus")].active_oos.sum()), "of", int((K.candidate_tier == "3_events20plus").sum()))
