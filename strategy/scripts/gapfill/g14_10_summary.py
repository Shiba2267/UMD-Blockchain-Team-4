"""G14 step 10: coverage numbers for the README / hand-off (reads the built tables only)."""
import pandas as pd, numpy as np
from g14_common import *

pd.set_option("display.width", 220)
R = pd.read_csv(CAL / "releases.csv")
core = R[(R.in_polymarket == True) | (R.in_spotify_top10 == True) | (R.in_hot100_top10 == True)]
ext = R[~R.index.isin(core.index)]
print("== releases.csv ==")
print("rows", len(R), "| core", len(core), "| extension", len(ext))
for nm, x in [("core", core), ("polymarket contenders", R[R.in_polymarket == True]), ("spotify global top-10", R[R.in_spotify_top10 == True]),
              ("hot100 top-10", R[R.in_hot100_top10 == True]), ("top-50 debut extension", ext)]:
    print(f"{nm}: n={len(x)} release_date={int(x.release_date.notna().sum())} album_name={int(x.album_name.notna().sum())} "
          f"album_release_date={int(x.album_release_date.notna().sum())} confidence={x.confidence.value_counts().to_dict()} "
          f"itunes_match={int((x.n_itunes_matches > 0).sum())} mb_queried={int(x.mb_fetched.fillna(False).astype(bool).sum())} mb_match={int((x.n_mb_matches > 0).sum())}")
print("release_date_source:", R.release_date_source.fillna("none").value_counts().to_dict())
print("hand_checked:", int(R.hand_checked.sum()), "| of which date changed by the hand check (source manual):", int(R.release_date_source.fillna("").str.startswith("manual").sum()))
top30 = R[R.in_polymarket == True].sort_values("pm_taker_usd", ascending=False).head(30)
print("top-30 by taker USD: hand_checked", int(top30.hand_checked.sum()), "| confidence", top30.confidence.value_counts().to_dict())
miss = R[R.release_date.isna()]
print("no release date:", len(miss), "| polymarket:", list(miss[miss.in_polymarket == True].key), "| other core:", list(miss[(miss.in_polymarket != True) & miss.index.isin(core.index)].key),
      "| extension:", list(miss[~miss.index.isin(core.index)].key))
print("low confidence (core):", list(core[core.confidence == "low"].key))
new = R[(R.release_date.fillna("") >= "2025-10-01")]
print("songs released since 2025-10-01:", len(new), "| on a Friday:", int((new.release_dow == "Fri").sum()), "| Thursday:", int((new.release_dow == "Thu").sum()),
      "| released_with_album:", int(new.released_with_album.sum()))
print("days release -> first Spotify chart day (new songs with both):")
d = new.days_release_to_sp_first_chart.dropna()
print(d.value_counts().sort_index().head(12).to_dict(), "| n", len(d))

print("\n== debuts.csv ==")
D = pd.read_csv(CAL / "debuts.csv")
nd = D[~D.left_censored]
print("rows", len(D), "| left_censored", int(D.left_censored.sum()), "| debuts", len(nd), "| first_chart_date range", nd.first_chart_date.min(), nd.first_chart_date.max())
print("complete_7d", int(nd.complete_7d.sum()), "| quality ok", int((nd.quality_flag == "ok").sum()), "| debut on Friday", int((nd.first_chart_dow == "Fri").sum()))
print("debut_type:", nd.debut_type.value_counts().to_dict())
for thr in (10, 50):
    x = nd[nd.debut_rank <= thr]
    print(f"debut rank<={thr}: n={len(x)} complete_7d={int(x.complete_7d.sum())} with release date={int(x.release_date.notna().sum())} types={x.debut_type.value_counts().to_dict()}")
cols = [f"d{k}_ratio" for k in range(2, 8)] + ["sum7_over_d1", "week2_over_week1"]
for nm, sel in [("new_release & Friday & debut rank<=50", (nd.debut_type == "new_release") & (nd.first_chart_dow == "Fri") & (nd.debut_rank <= 50)),
                ("new_release & Friday & debut rank<=10", (nd.debut_type == "new_release") & (nd.first_chart_dow == "Fri") & (nd.debut_rank <= 10)),
                ("catalog_entry", nd.debut_type == "catalog_entry")]:
    x = nd[sel]
    print(f"\n{nm}: n={len(x)}")
    print(pd.DataFrame({"count": x[cols].count(), "q25": x[cols].quantile(.25), "median": x[cols].median(), "q75": x[cols].quantile(.75)}).T.round(3).to_string())
print("quality flags:", nd.quality_flag.str.split(";").explode().value_counts().to_dict())

print("\n== catalysts.csv ==")
C = pd.read_csv(CAL / "catalysts.csv", dtype=str).fillna("")
print("rows", len(C), "| range", C.date.min(), C.date.max(), "| in requested window (<=2027-01-31):", int((C.in_requested_window == "True").sum()))
print(C.type.value_counts().to_dict())
print("source:", C.source.str.replace(r" \(.*", "", regex=True).value_counts().to_dict())
print("with source_url:", int((C.source_url != "").sum()), "| without:", C[C.source_url == ""].source.value_counts().to_dict())
print("upcoming:", int((C.is_upcoming == "True").sum()), C[C.is_upcoming == "True"].type.value_counts().to_dict())
print("per month:", C.date.str[:7].value_counts().sort_index().to_dict())
A = pd.read_csv(CAL / "album_releases_wiki.csv")
print("\n== album_releases_wiki.csv ==")
print("rows", len(A), "| dated", int(A.release_date.notna().sum()), "| range", A.release_date.min(), A.release_date.max(), "| by page", A.source_page.value_counts().to_dict())
up = A[A.is_upcoming == True]
print("upcoming dated rows:", len(up), "| Dec 2026:", int(up.release_date.fillna("").str.startswith("2026-12").sum()), "| Jan 2027:", int(up.release_date.fillna("").str.startswith("2027-01").sum()),
      "| later 2027:", int((up.release_date.fillna("") > "2027-01-31").sum()), "| unscheduled/TBA:", int((A.date_quality == "unscheduled").sum()))
print("upcoming with chart artists:", up[up.artist_tier.isin(["A", "B", "C"])][["release_date", "artist", "album", "artist_tier"]].to_string(index=False))
if (CAL / "artist_albums_itunes.csv").exists():
    I = pd.read_csv(CAL / "artist_albums_itunes.csv")
    print("\nartist_albums_itunes.csv rows", len(I), "| artists", I.primary_artist.nunique())
