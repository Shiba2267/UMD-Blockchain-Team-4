"""G08 step f: independent check of the free-source reconstruction (us_daily_reconstructed_free.parquet, built by
`g08_e_build.py --no-official`, i.e. WITHOUT official files) against the official Spotify charts API files that a teammate's G20 pull has left in spotify/official/raw/ (read-only;
this script makes no request). Compares every reconstructed cell with the official value for the same song and day.
Output: g08_tables/validation_vs_official.csv (summary by flag/method), g08_tables/validation_vs_official_mismatches.csv"""
import os, re, glob, gzip, json
import numpy as np, pandas as pd
from g08_common import *

TAB = os.path.join(OUT, "g08_tables")
R = pd.read_parquet(os.path.join(OUT, "us_daily_reconstructed_free.parquet"))   # built by g08_e_build.py --no-official
rows = []
files = sorted(glob.glob(os.path.join(OUT, "official", "raw", "regional-us-daily_*.json.gz")))
for f in files:
    d = re.search(r"_(\d{4}-\d{2}-\d{2})\.json", f).group(1)
    try:
        js = json.loads(gzip.open(f).read())
    except Exception:
        continue
    if (js.get("displayChart", {}).get("date") or d)[:10] != d:
        continue
    for e in js.get("entries", []):
        ce, tm = e.get("chartEntryData", {}), e.get("trackMetadata", {})
        if ce.get("rankingMetric", {}).get("type") == "STREAMS" and tm.get("trackUri"):
            rows.append((pd.Timestamp(d), tm["trackUri"].split(":")[-1], int(ce["currentRank"]), float(ce["rankingMetric"]["value"]), tm.get("trackName")))
OF = pd.DataFrame(rows, columns=["stream_date", "track_id", "off_rank", "off_streams", "off_title"])
if OF.empty:
    print("no official files on disk - nothing to validate"); raise SystemExit
days = OF.stream_date.nunique()
print(f"official US daily files {len(files)} | days {days} ({OF.stream_date.min().date()} .. {OF.stream_date.max().date()}) | rows {len(OF)}")
idmap = R[["song_key", "all_track_ids"]].drop_duplicates()
idmap = idmap.assign(track_id=idmap.all_track_ids.str.split("|")).explode("track_id")[["song_key", "track_id"]].drop_duplicates("track_id")
OF = OF.merge(idmap, on="track_id", how="left")
print("official rows whose track id is known to the reconstruction:", int(OF.song_key.notna().sum()), "of", len(OF))
ofs = OF.dropna(subset=["song_key"]).groupby(["song_key", "stream_date"]).agg(off_streams=("off_streams", "max"), off_rank=("off_rank", "min")).reset_index()
J = R.merge(ofs, on=["song_key", "stream_date"], how="inner")
J = J[J.us_streams.notna()]
J["rel_err"] = (J.us_streams.astype(float) - J.off_streams) / J.off_streams
J["meth"] = J.method.str.replace(r"_\dunknown$", "", regex=True)
J["src_grp"] = np.where(J.flag == "observed", J.source, J.meth)


def agg(g):
    a = g.rel_err.abs()
    return pd.Series(dict(n=len(g), exact=int((a == 0).sum()), within_0p5pct=int((a <= .005).sum()), within_2pct=int((a <= .02).sum()), within_5pct=int((a <= .05).sum()),
                          within_10pct=int((a <= .10).sum()), median_abs_rel_err=a.median(), p90_abs_rel_err=a.quantile(.9), max_abs_rel_err=a.max()))


sm = J.groupby(["flag", "src_grp"]).apply(agg, include_groups=False).reset_index()
tot = J.groupby("flag").apply(agg, include_groups=False).reset_index().assign(src_grp="ALL")
sm = pd.concat([sm, tot]).sort_values(["flag", "src_grp"])
sm["source"] = "us_daily_reconstructed_free.parquet vs spotify/official/raw"
sm.to_csv(os.path.join(TAB, "validation_vs_official.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(sm.drop(columns="source").to_string(index=False))
ap = J[J.flag == "derived_approx"].copy()
if len(ap):
    ap["n_unknown"] = ap.method.str.extract(r"_(\d)unknown$")[0]
    print("\napprox cells by number of unknown days in the week:")
    print(ap.groupby(["meth", "n_unknown"]).apply(agg, include_groups=False)[["n", "within_5pct", "within_10pct", "median_abs_rel_err", "p90_abs_rel_err"]].to_string())
ex = J[J.flag.isin(["observed", "derived_exact"])]
print(f"\nAGREEMENT, free-source exact cells vs official: {int((ex.rel_err == 0).sum())} of {len(ex)} identical "
      f"({100 * (ex.rel_err == 0).mean():.3f}%) on {ex.stream_date.nunique()} overlapping days")
J[["stream_date", "song_key", "flag", "method", "source", "us_streams", "off_streams", "off_rank", "rel_err"]].assign(
    check="free reconstruction vs official").to_csv(os.path.join(TAB, "validation_vs_official_cells.csv"), index=False)
mm = J[(J.flag.isin(["observed", "derived_exact"])) & (J.rel_err != 0)]
mm[["stream_date", "song_key", "track_id", "title", "flag", "method", "source", "us_streams", "off_streams", "off_rank", "rel_err", "quality"]].to_csv(
    os.path.join(TAB, "validation_vs_official_mismatches.csv"), index=False)
print(f"\nobserved/derived_exact cells that differ from official: {len(mm)} (g08_tables/validation_vs_official_mismatches.csv)")
print(mm.groupby(["song_key", "flag", "method"]).size().sort_values(ascending=False).head(15).to_string())
# cells we call missing although the official chart has the song that day
miss = R[R.flag == "missing"].merge(ofs, on=["song_key", "stream_date"], how="inner")
print(f"\ncells flagged missing that the official Top 200 does contain: {len(miss)} | of which we had marked off_daily_top200: {int((miss.method == 'off_daily_top200').sum())}")
# share of official Top-200 cells that the reconstruction has, by flag
allc = ofs.merge(R[["song_key", "stream_date", "flag"]], on=["song_key", "stream_date"], how="left")
allc["flag"] = allc.flag.fillna("absent_from_table")
print("\nofficial Top-200 cells (ids known) by reconstruction flag:"); print(allc.flag.value_counts().to_string())
t10 = OF[OF.off_rank <= 10].merge(R[["song_key", "stream_date", "flag"]], on=["song_key", "stream_date"], how="left")
t10["flag"] = t10.flag.fillna("absent_from_table")
print("\nofficial daily top-10 cells by reconstruction flag:"); print(t10.flag.value_counts().to_string())
