"""G14 step 2b: iTunes fallback for songs the song search does not return (e.g. Bad Bunny, A$AP Rocky album tracks).
Route: artist id (from any cached search result by that artist) -> artist album list -> track lists of albums released
in the 500 days before the song's first Spotify chart day -> title match.
Writes a search-like cache file raw/itunes/search_<key>_f.json so g14_03 picks it up. >=3.1s between requests."""
import json, glob
import pandas as pd
from g14_common import *
from g14_02_releases_fetch import it_matches, IT_GAP

U = pd.read_csv(CAL / "song_universe.csv")
todo = []
for row in U.to_dict("records"):
    tq, aq, mt, must = song_query(row)
    n = 0
    for v in "abcde":
        p = cache_path("itunes", f"search_{row['key']}_{v}")
        if p.exists():
            n += len(it_matches(json.loads(p.read_text(encoding="utf-8")), row, mt, must))
    if n == 0:
        todo.append(row)
print("songs without an iTunes search match:", len(todo), flush=True)

# artist ids from every cached search file
aid = {}
for f in glob.glob(str(RAW / "itunes" / "search_*.json")):
    try:
        for r in json.loads(open(f, encoding="utf-8").read()).get("results", []):
            if r.get("artistId") and r.get("artistName"):
                aid.setdefault(nkey(r["artistName"]), {}).setdefault(int(r["artistId"]), 0)
                aid[nkey(r["artistName"])][int(r["artistId"])] += 1
    except Exception:
        pass
found = 0
for row in todo:
    tq, aq, mt, must = song_query(row)
    pa = akey(row["primary_artist"])
    out_p = cache_path("itunes", f"search_{row['key']}_f")
    if out_p.exists():
        found += bool(json.loads(out_p.read_text(encoding="utf-8")).get("results"))
        continue
    if pa not in aid:
        print("no artist id for", row["key"], flush=True)
        continue
    a = max(aid[pa], key=aid[pa].get)
    j, fc = cached_json("itunes", f"artist_albums_{a}", "https://itunes.apple.com/lookup", {"id": a, "entity": "album", "limit": 200, "country": "US"}, min_gap=IT_GAP)
    albums = [r for r in (j or {}).get("results", []) if r.get("wrapperType") == "collection"]
    spf = row.get("sp_first_date") if isinstance(row.get("sp_first_date"), str) else "2026-12-01"
    lo = (pd.Timestamp(spf) - pd.Timedelta(days=500)).date().isoformat()
    hi = (pd.Timestamp(spf) + pd.Timedelta(days=2)).date().isoformat()
    cand = [r for r in albums if lo <= (r.get("releaseDate") or "")[:10] <= hi]
    # single with the same title first, then albums newest first
    cand = sorted(cand, key=lambda r: (not title_match(r.get("collectionName", "").replace(" - Single", ""), mt), r.get("releaseDate", "")), reverse=False)
    cand = cand[:1] + sorted(cand[1:], key=lambda r: r.get("releaseDate", ""), reverse=True)
    hits = []
    for c in cand[:8]:
        t, fc = cached_json("itunes", f"album_tracks_{c['collectionId']}", "https://itunes.apple.com/lookup",
                            {"id": c["collectionId"], "entity": "song", "limit": 200, "country": "US"}, min_gap=IT_GAP)
        m = it_matches(t, row, mt, must)
        if m:
            hits += m
            break
    out_p.write_text(json.dumps({"resultCount": len(hits), "results": hits, "note": "album-track fallback"}), encoding="utf-8")
    found += bool(hits)
    print(row["key"], "| artist", a, "| albums in window", len(cand), "| hit", [(h.get("trackName"), h.get("collectionName"), h.get("releaseDate", "")[:10]) for h in hits[:1]], flush=True)
print("fallback matched", found, "of", len(todo))
