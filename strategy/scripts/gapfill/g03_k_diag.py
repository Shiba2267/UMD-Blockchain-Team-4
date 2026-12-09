"""G03 step k: diagnostics on the built tables (no network, writes nothing)."""
import os, glob
import pandas as pd
from g03_common import OUT, RAW, PROBE
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 500)
for reg in ("global", "us"):
    F = pd.read_parquet(os.path.join(OUT, f"weekly_top200_{reg}.parquet"))
    w = pd.to_datetime(F.week_end_thursday)
    print(reg, "rows", len(F), "weeks", w.nunique(), "range", w.min().date(), w.max().date())
    nt = F[w.dt.dayofweek != 3]
    print(" non-Thursday week rows:", len(nt), nt.groupby(["week_end_thursday", "quality"]).size().to_dict())
    print(" replacement-char rows:", int(F.artist_title_raw.fillna("").str.contains("�").sum()),
          "| mojibake-looking:", int(F.artist_title_raw.fillna("").str.contains("Ã|â€").sum()))
    print(" null track_id", int(F.track_id.isna().sum()), "null title", int(F.title.isna().sum()), "null streams", int(F.streams.isna().sum()),
          "null rank", int(F["rank"].isna().sum()))
    d = F[F["rank"].notna()].duplicated(["week_end_thursday", "rank"]).sum()
    print(" duplicate (week, rank):", int(d), "| duplicate (week, track_id):", int(F.duplicated(["week_end_thursday", "track_id"]).sum()))
    s = F[F.quality.str.contains("suspect")]
    for _, x in s.iterrows():
        g = F[(F.week_end_thursday == x.week_end_thursday) & F["rank"].between(x["rank"] - 2, x["rank"] + 2)]
        print(g[["week_end_thursday", "rank", "rank_is_estimated", "title", "streams", "source", "quality"]].to_string(header=False))
        print()
    c = pd.read_csv(os.path.join(RAW, "cdx", f"cdx_{reg}_weekly_20261201.csv"), dtype=str)
    have = {os.path.basename(f)[:14] for d_ in (os.path.join(PROBE, "wb", f"{reg}_weekly"), os.path.join(RAW, "wb", f"{reg}_weekly")) for f in glob.glob(os.path.join(d_, "*.html"))}
    print(" CDX captures", len(c), "| distinct digests", c.digest.nunique() if "digest" in c else None, "| on disk", len(have),
          "| CDX timestamps not on disk", int((~c.timestamp.isin(have)).sum()), "| by year:", c.timestamp.str[:4].value_counts().sort_index().to_dict())
    if "digest" in c:
        hd = set(c[c.timestamp.isin(have)].digest)
        print(" digests never downloaded:", int((~c.digest.isin(hd)).drop_duplicates().sum()), c[~c.digest.isin(hd)].drop_duplicates("digest").timestamp.tolist()[:40])
