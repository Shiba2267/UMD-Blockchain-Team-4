"""G14 step 2: fetch raw release metadata for every song in song_universe.csv.
 - iTunes Search API (song search; >=3.1s between requests, ~19/min) + album lookups (batched ids)
 - MusicBrainz recording search (>=1.2s between requests)
Raw JSON cached in data_ext/calendar/raw/{itunes,musicbrainz}/ ; re-running skips cached keys.
Writes data_ext/calendar/raw/fetch_index.csv (which query produced which cache file)."""
import sys, json
import pandas as pd
from g14_common import *

U = pd.read_csv(CAL / "song_universe.csv")
IT_GAP, MB_GAP = 3.1, 1.2
idx = []
fails = {"itunes": 0, "musicbrainz": 0}


def it_search(term, tag, **extra):
    j, fc = cached_json("itunes", "search_" + tag, "https://itunes.apple.com/search",
                        {"term": term, "entity": "song", "limit": 50, "country": "US", **extra}, min_gap=IT_GAP)
    return j


def it_matches(j, row, mt, must):
    out = []
    for r in (j or {}).get("results", []):
        if r.get("kind") != "song":
            continue
        if not title_match(r.get("trackName", ""), mt):
            continue
        if not artist_match(r.get("artistName", ""), row):
            continue
        if must and must not in nkey(r.get("trackName", "") + r.get("artistName", "")):
            continue
        out.append(r)
    return out


def mb_search(q, tag):
    j, fc = cached_json("musicbrainz", "rec_" + tag, "https://musicbrainz.org/ws/2/recording",
                        {"query": q, "fmt": "json", "limit": 50}, min_gap=MB_GAP, max_try=6, backoff_base=1.5)   # 503 "server busy": retry after 3,6,12,24,48 s
    return j


def mb_artist_names(r):
    return " ".join(a.get("name", "") + " " + (a.get("artist") or {}).get("name", "") for a in r.get("artist-credit", []))


def mb_matches(j, row, mt, must):
    out = []
    for r in (j or {}).get("recordings", []):
        an = mb_artist_names(r)
        if not title_match(r.get("title", ""), mt) or not artist_match(an, row):
            continue
        if must and must not in nkey(r.get("title", "") + an + (r.get("disambiguation") or "")):
            continue
        out.append(r)
    return out


if __name__ == "__main__":
    MODE = sys.argv[1] if len(sys.argv) > 1 else "both"   # itunes | mb | both
    for n, row in enumerate(U.to_dict("records")):
        tq, aq, mt, must = song_query(row)
        key = row["key"]
        # ---- iTunes: up to 3 query variants until a title+artist match appears
        variants = [("a", f"{tq} {aq}"), ("b", tq), ("c", f"{tq} {row['artist_full']}"), ("d", f"{aq} {tq}"), ("e", tq)]
        got = 0
        for v, term in variants:
            if MODE == "mb":
                break
            if v == "c" and str(row["artist_full"]) == str(aq):
                continue
            j = it_search(term, f"{key}_{v}", **({"attribute": "songTerm", "limit": 200} if v == "e" else {}))
            if j is None:
                fails["itunes"] += 1
                idx.append(dict(key=key, source="itunes", variant=v, term=term, n_results=-1, n_match=0))
                continue
            m = it_matches(j, row, mt, must)
            idx.append(dict(key=key, source="itunes", variant=v, term=term, n_results=j.get("resultCount", 0), n_match=len(m)))
            got = len(m)
            if got:
                break
        # ---- MusicBrainz
        t_esc = tq.replace('"', '')
        a_esc = str(row["primary_artist"]).replace('"', '')
        mvars = [("a", f'recording:"{t_esc}" AND artist:"{a_esc}"'), ("c", f'"{t_esc}" AND artist:"{a_esc}"')]
        gotm = 0
        for v, q in mvars:
            if MODE == "itunes":
                break
            j = mb_search(q, f"{key}_{v}")
            if j is None:
                fails["musicbrainz"] += 1
                idx.append(dict(key=key, source="musicbrainz", variant=v, term=q, n_results=-1, n_match=0))
                continue
            m = mb_matches(j, row, mt, must)
            idx.append(dict(key=key, source="musicbrainz", variant=v, term=q, n_results=j.get("count", 0), n_match=len(m)))
            gotm = len(m)
            if gotm:
                break
        print(f"[{n + 1}/{len(U)}] {key}: itunes_match={got} mb_match={gotm}", flush=True)
        if fails["itunes"] > 25 or fails["musicbrainz"] > 25:
            print("too many failures, stopping", fails, flush=True)
            break
    pd.DataFrame(idx).to_csv(RAW / f"fetch_index_{MODE}.csv", index=False, encoding="utf-8")
    if MODE == "mb":
        print("done; failures", fails, flush=True)
        sys.exit(0)

    # ---- iTunes album lookups for every matched collection (batched)
    cids = set()
    for row in U.to_dict("records"):
        tq, aq, mt, must = song_query(row)
        for v in "abcdef":
            p = cache_path("itunes", f"search_{row['key']}_{v}")
            if p.exists():
                for r in it_matches(json.loads(p.read_text(encoding="utf-8")), row, mt, must):
                    if r.get("collectionId"):
                        cids.add(int(r["collectionId"]))
    cids = sorted(cids)
    print("collections to look up:", len(cids), flush=True)
    for i in range(0, len(cids), 40):
        chunk = cids[i:i + 40]
        tag = f"lookup_{chunk[0]}_{chunk[-1]}_{len(chunk)}"
        j, fc = cached_json("itunes", tag, "https://itunes.apple.com/lookup", {"id": ",".join(map(str, chunk)), "country": "US"}, min_gap=IT_GAP)
        print("  lookup", i, "n", (j or {}).get("resultCount"), "cache" if fc else "net", flush=True)
    print("done; failures", fails, flush=True)
