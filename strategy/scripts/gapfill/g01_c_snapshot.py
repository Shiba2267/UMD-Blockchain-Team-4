"""G01 refresh helper - snapshot per-event row counts of the pm tables BEFORE a refresh, and compare AFTER.
Usage: python g01_c_snapshot.py before   -> pm/raw/refresh_snapshot_before.csv (+ copies of the small csv tables)
       python g01_c_snapshot.py after    -> prints the comparison, writes pm/raw/refresh_compare.csv
Coverage counts only; no price-vs-outcome analysis."""
import sys, shutil
from g01_lib import *
sys.stdout.reconfigure(encoding="utf-8")
mode = sys.argv[1]
SNAP = RAW / "refresh_snapshot_before.csv"


def counts():
    E = pd.read_csv(PM / "event_master.csv")
    P = pd.read_parquet(PM / "prices_10m_all.parquet", columns=["event_id", "market_id", "ts"])
    A = pd.read_parquet(PM / "tape_all_roles.parquet", columns=["event_id", "ts", "is_taker"])
    M = pd.read_parquet(PM / "markets_all.parquet", columns=["event_id", "market_id", "is_named"])
    c = E[["event_id", "family", "rank", "title_date", "status", "is_holdout", "winner_label", "tape_final"]].copy()
    c["n_markets"] = c.event_id.map(M.groupby("event_id").size())
    c["n_named"] = c.event_id.map(M[M.is_named].groupby("event_id").size())
    c["price_rows"] = c.event_id.map(P.groupby("event_id").size()).fillna(0).astype(int)
    c["price_markets"] = c.event_id.map(P.groupby("event_id").market_id.nunique()).fillna(0).astype(int)
    c["price_max_ts"] = c.event_id.map(P.groupby("event_id").ts.max())
    c["tape_rows"] = c.event_id.map(A.groupby("event_id").size()).fillna(0).astype(int)
    c["taker_rows"] = c.event_id.map(A[A.is_taker].groupby("event_id").size()).fillna(0).astype(int)
    c["tape_max_ts"] = c.event_id.map(A.groupby("event_id").ts.max())
    one = {}
    for fam in ("spotify_global", "spotify_us", "billboard_hot100"):
        f = PM / "prices_1m" / f"{fam}.parquet"
        if f.exists():
            d = pd.read_parquet(f, columns=["event_id", "ts"])
            one.update(d.groupby("event_id").size().to_dict())
    c["rows_1m"] = c.event_id.map(one).fillna(0).astype(int)
    tot = dict(markets=len(M), prices=len(P), tape=len(A), p_max=utc_str(P.ts.max()), a_max=utc_str(A.ts.max()), rows_1m=int(c.rows_1m.sum()))
    return c, tot


if mode == "before":
    c, tot = counts()
    c.to_csv(SNAP, index=False)
    bk = RAW / "backup_before_refresh"; bk.mkdir(exist_ok=True)
    for n in ("event_master.csv", "market_master.csv", "resolutions.csv", "README.md"):
        shutil.copy2(PM / n, bk / n)
    print("snapshot", len(c), "events", tot)
    print(c.groupby(["family", "rank", "status"]).size().to_string())
else:
    b = pd.read_csv(SNAP); c, tot = counts()
    print("AFTER totals", tot, "| events", len(c), "| before events", len(b))
    x = b.merge(c, on="event_id", how="outer", suffixes=("_b", "_a"), indicator=True)
    print("merge:", x._merge.value_counts().to_dict())
    old = x[x._merge == "both"]
    for col in ("n_markets", "n_named", "price_rows", "price_markets", "tape_rows", "taker_rows", "rows_1m"):
        d = old[col + "_a"] - old[col + "_b"]
        print(f"{col:14s} old events: shrunk {int((d < 0).sum())}, same {int((d == 0).sum())}, grew {int((d > 0).sum())}, net {int(d.sum())}")
        if (d < 0).any(): print(old[d < 0][["event_id", "family_b", "rank_b", "title_date_b", "status_b", "status_a", col + "_b", col + "_a"]].to_string())
    ch = old[old.status_b != old.status_a]
    print("status changes:", len(ch)); print(ch[["event_id", "family_a", "rank_a", "title_date_a", "status_b", "status_a"]].to_string())
    new = x[x._merge == "right_only"]
    print("new events:", len(new)); print(new[["event_id", "family_a", "rank_a", "title_date_a", "status_a", "is_holdout_a", "n_named_a", "price_rows_a", "tape_rows_a"]].to_string())
    gone = x[x._merge == "left_only"]
    print("events gone:", len(gone)); print(gone[["event_id", "family_b", "rank_b", "title_date_b"]].to_string())
    x.to_csv(RAW / "refresh_compare.csv", index=False)
    E = pd.read_csv(PM / "event_master.csv")
    print(E.groupby(["family", "rank", "status"]).size().to_string())
    H = E[E.is_holdout]
    print("holdout events", len(H), "| resolved with winner_label", int(((H.status == "resolved") & H.winner_label.notna() & (H.winner_label != "")).sum()))
    print(H.groupby(["family", "rank"]).agg(n=("event_id", "size"), resolved=("status", lambda s: (s == "resolved").sum()), open=("status", lambda s: (s == "open").sum()),
                                           with_winner=("winner_label", lambda s: s.notna().sum()), first=("title_date", "min"), last=("title_date", "max")).to_string())
