"""G09 step B - build pm/prices_1m/<family>.parquet from raw/prices_1m (no network) and record what the endpoint returned.
Outputs: pm/prices_1m/{spotify_global,spotify_us,billboard_hot100}.parquet, pm/prices_1m/availability_by_market.csv,
         pm/prices_1m/availability_by_event_month.csv
Usage: python g09_b_build_1m.py"""
import sys
from g01_lib import *
sys.stdout.reconfigure(encoding="utf-8")
D = RAW / "prices_1m"; O = PM / "prices_1m"; O.mkdir(parents=True, exist_ok=True)
M = pd.read_parquet(PM / "markets_all.parquet"); M = M[M.is_named]
MM = pd.read_csv(PM / "market_master.csv", usecols=["market_id", "n_price_points_10m", "tradable_from_utc", "last_price_utc"])
E = pd.read_csv(PM / "event_master.csv", usecols=["event_id", "resolution_time_utc"])
res_ts = dict(zip(E.event_id, (pd.to_datetime(E.resolution_time_utc) - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1)))
av = []; tot = 0
for fam, gm in M.groupby("family"):
    parts = []
    for r in gm.itertuples():
        f = D / f"{r.market_id}.json.gz"
        row = dict(family=fam, rank=r.rank, event_id=r.event_id, title_date=r.title_date, market_id=r.market_id, label=r.label, closed=r.closed, is_holdout=r.is_holdout)
        if not f.exists():
            row.update(raw_file=False); av.append(row); continue
        j = rjson(f); h = j["history"]; w = j["windows"]
        row.update(raw_file=True, final=j["final"], fetched_at_utc=utc_str(j["fetched_at"]), n_windows=len(w), n_windows_http200=sum(x[2] == 200 for x in w),
                   n_windows_empty=sum(x[2] == 200 and x[3] == 0 for x in w), http_statuses=",".join(sorted({str(x[2]) for x in w})),
                   first_error=next((x[4] for x in w if x[2] != 200), ""), requested_from_utc=utc_str(w[0][0]) if w else None, requested_to_utc=utc_str(w[-1][1]) if w else None)
        if h:
            a = np.array(h, dtype="float64"); ts = a[:, 0].astype("int64")
            d = pd.DataFrame({"market_id": np.int64(r.market_id), "ts": ts, "yes_mid": a[:, 1]}).drop_duplicates("ts").sort_values("ts")
            gaps = np.diff(d.ts.values) if len(d) > 1 else np.array([0])
            row.update(n_points_1m=len(d), first_1m_utc=utc_str(d.ts.iloc[0]), last_1m_utc=utc_str(d.ts.iloc[-1]), median_spacing_s=float(np.median(gaps)),
                       share_gaps_le_90s=float((gaps <= 90).mean()), max_gap_min=float(gaps.max() / 60), minutes_spanned=float((d.ts.iloc[-1] - d.ts.iloc[0]) / 60 + 1))
            d["event_id"] = np.int64(r.event_id); d["rank"] = np.int8(r.rank)
            rt = res_ts.get(r.event_id)
            d["after_event_resolution"] = (d.ts > rt) if rt is not None and not pd.isna(rt) else False
            parts.append(d)
        else:
            row.update(n_points_1m=0)
        av.append(row)
    P = pd.concat(parts, ignore_index=True)
    P = P.merge(gm[["market_id", "title_date", "tracking_week_thu", "is_holdout"]], on="market_id")
    P["ts_utc"] = pd.to_datetime(P.ts, unit="s"); P["price_date"] = P.ts_utc.dt.normalize()
    P["family"] = fam; P["family"] = P.family.astype("category")
    P["source"] = "clob prices-history fidelity=1 (g09 pull)"; P["source"] = P.source.astype("category")
    P = P[["market_id", "event_id", "family", "rank", "title_date", "tracking_week_thu", "ts", "ts_utc", "price_date", "yes_mid", "after_event_resolution", "is_holdout", "source"]]
    P = P.sort_values(["event_id", "market_id", "ts"]).reset_index(drop=True)
    P.to_parquet(O / f"{fam}.parquet", index=False)
    tot += len(P)
    print(fam, "rows", len(P), "markets", P.market_id.nunique(), "events", P.event_id.nunique(), P.ts_utc.min(), "->", P.ts_utc.max(), "| rows after event resolution", int(P.after_event_resolution.sum()), flush=True)
    del P, parts
AV = pd.DataFrame(av).merge(MM, on="market_id", how="left")
AV["points_1m_per_10m_point"] = AV.n_points_1m / AV.n_price_points_10m
AV["has_10m_but_no_1m"] = (AV.n_price_points_10m.fillna(0) > 0) & (AV.n_points_1m.fillna(0) == 0)
AV["source"] = "clob prices-history fidelity=1"
AV.to_csv(O / "availability_by_market.csv", index=False, encoding="utf-8")
AV["event_month"] = pd.to_datetime(AV.title_date).dt.strftime("%Y-%m")
S = AV.groupby("event_month").agg(markets=("market_id", "size"), raw_files=("raw_file", "sum"), with_1m_points=("n_points_1m", lambda s: (s.fillna(0) > 0).sum()),
        with_10m_points=("n_price_points_10m", lambda s: (s.fillna(0) > 0).sum()), has_10m_but_no_1m=("has_10m_but_no_1m", "sum"), points_1m=("n_points_1m", "sum"),
        median_spacing_s=("median_spacing_s", "median"), median_share_gaps_le_90s=("share_gaps_le_90s", "median"), median_ratio_1m_to_10m=("points_1m_per_10m_point", "median"),
        non200_windows=("n_windows", "sum")).reset_index()
S["non200_windows"] = AV.groupby("event_month").apply(lambda g: int((g.n_windows.fillna(0) - g.n_windows_http200.fillna(0)).sum())).values
S.to_csv(O / "availability_by_event_month.csv", index=False)
pd.set_option("display.width", 250)
print(S.to_string())
print("TOTAL rows", tot, "| named markets", len(AV), "| raw files", int(AV.raw_file.sum()), "| with 1m points", int((AV.n_points_1m.fillna(0) > 0).sum()),
      "| with 10m points", int((AV.n_price_points_10m.fillna(0) > 0).sum()), "| has 10m but no 1m", int(AV.has_10m_but_no_1m.sum()), "| not final", int((AV.final == False).sum()))
print("overall median spacing", AV.median_spacing_s.median(), "| share of markets with median spacing 60s", float((AV.median_spacing_s == 60).mean()))
