"""G14 step 7: iTunes album list for every primary artist of a Polymarket contender / top-10 song (core universe).
One lookup per artist: itunes.apple.com/lookup?id=<artistId>&entity=album&limit=200 (>=3.1s spacing).
Used for deluxe / remix / live-edition drops and as a cross-check of the Wikipedia album lists.
Needs releases.csv (for itunes_artist_id). Cache: raw/itunes/artist_albums_<id>.json
Output: data_ext/calendar/artist_albums_itunes.csv"""
import json
import pandas as pd
from g14_common import *

R = pd.read_csv(CAL / "releases.csv")
core = R[(R.in_polymarket == True) | (R.in_spotify_top10 == True) | (R.in_hot100_top10 == True)]
core = core[core.itunes_artist_id.notna() & core.itunes_artist_name.notna()]
# keep the artist id only when the iTunes artist string starts with our primary artist (avoid collaborators' ids)
core = core[[nkey(a).startswith(akey(p)) for a, p in zip(core.itunes_artist_name, core.primary_artist)]]
arts = core.groupby("primary_artist").itunes_artist_id.agg(lambda x: int(x.value_counts().index[0])).to_dict()
print("artists", len(arts), flush=True)
rows = []
for n, (name, aid) in enumerate(sorted(arts.items())):
    j, fc = cached_json("itunes", f"artist_albums_{aid}", "https://itunes.apple.com/lookup",
                        {"id": aid, "entity": "album", "limit": 200, "country": "US"}, min_gap=3.1)
    if not j:
        print("FAIL", name, aid, flush=True)
        continue
    k = 0
    for r in j.get("results", []):
        if r.get("wrapperType") != "collection":
            continue
        k += 1
        rows.append(dict(primary_artist=name, itunes_artist_id=aid, collection_id=r.get("collectionId"), collection_name=r.get("collectionName"),
                         collection_artist=r.get("artistName"), release_date=(r.get("releaseDate") or "")[:10], track_count=r.get("trackCount"),
                         collection_type=r.get("collectionType"), url=r.get("collectionViewUrl")))
    print(f"[{n + 1}/{len(arts)}] {name} ({aid}): {k} collections", "cache" if fc else "net", flush=True)
A = pd.DataFrame(rows).drop_duplicates(["collection_id"])
A["source"] = "itunes_lookup_artist_albums"
A.to_csv(CAL / "artist_albums_itunes.csv", index=False, encoding="utf-8")
w = A[(A.release_date >= "2025-10-01") & (A.release_date <= "2027-01-31")]
print("collections", len(A), "| in 2025-10..2027-01:", len(w), "| artists with >=1 in window", w.primary_artist.nunique())
