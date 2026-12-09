"""G14 step 9: third-source evidence for the hand check of the N most-traded Polymarket songs.
For each song: Wikipedia search -> song article -> infobox 'released' / 'album' fields (MediaWiki API, cached).
Output: data_ext/calendar/releases_handcheck_top30.csv (evidence table; the verdict columns are filled by
releases_manual_overrides.csv, which is written by hand after reading this table)."""
import re, sys
import pandas as pd
from g14_common import *

API = "https://en.wikipedia.org/w/api.php"
GAP = 4.0
MODE = sys.argv[1] if len(sys.argv) > 1 else "30"   # "<N>" = N most-traded Polymarket songs | "lowconf" = core rows with low/none confidence
R = pd.read_csv(CAL / "releases.csv")
if MODE == "lowconf":
    core = R[(R.in_polymarket == True) | (R.in_spotify_top10 == True) | (R.in_hot100_top10 == True)]
    top = core[core.confidence.isin(["low", "none"]) & (core.hand_checked != True)]
    OUT = "releases_handcheck_lowconf.csv"
else:
    top = R[R.in_polymarket == True].sort_values("pm_taker_usd", ascending=False).head(int(MODE))
    OUT = "releases_handcheck_top30.csv"
rows = []
for r in top.to_dict("records"):
    tq = clean_title(r["title"]).replace(" + Zara Larsson", "")
    mt = r["key"].split("|")[0].split("~")[0]
    if r["key"].startswith("stateside"):
        mt = "stateside"
    j, fc = cached_json("wiki", f"songsearch_{r['key']}", API, {"action": "query", "list": "search", "srsearch": f"{tq} {r['primary_artist']} song",
                                                               "srlimit": 5, "format": "json", "formatversion": 2}, min_gap=GAP)
    hits = [h["title"] for h in (j or {}).get("query", {}).get("search", [])]
    page = next((h for h in hits if nkey(re.sub(r"\s*\(.*?\)$", "", h)) == mt), None)
    o = dict(key=r["key"], title=r["title"], primary_artist=r["primary_artist"], pm_taker_usd=r["pm_taker_usd"], release_date_auto=r["release_date"],
             confidence_auto=r["confidence"], release_date_itunes=r["release_date_itunes"], release_date_musicbrainz=r["release_date_musicbrainz"],
             sp_first_chart_date=r["sp_first_chart_date"], album_auto=r["album_name"], album_release_date_auto=r["album_release_date"],
             wiki_search_hits=" | ".join(hits), wiki_page=page)
    if page:
        w, fc = cached_json("wiki", "wt_" + page, API, {"action": "query", "prop": "revisions", "rvprop": "ids|timestamp|content", "rvslots": "main",
                                                         "redirects": 1, "titles": page, "format": "json", "formatversion": 2}, min_gap=GAP)
        pg = (w or {}).get("query", {}).get("pages", [{}])[0]
        if pg.get("revisions"):
            tx = pg["revisions"][0]["slots"]["main"]["content"]
            o["wiki_revid"] = pg["revisions"][0]["revid"]
            o["wiki_url"] = f"https://en.wikipedia.org/w/index.php?title={page.replace(' ', '_')}&oldid={o['wiki_revid']}"
            o["wiki_artist_in_page"] = nkey(r["primary_artist"]) in nkey(tx[:6000])
            rel = re.findall(r"^\s*\|\s*released\s*=\s*(.+)$", tx, re.M)
            o["wiki_released_raw"] = " || ".join(x[:120] for x in rel[:3])
            ds = [parse_date_field(x)[0] for x in rel]
            ds = [d for d in ds if d]
            o["wiki_released_first_infobox"] = ds[0] if ds else None
            o["wiki_released_all"] = ";".join(ds)
            al = re.findall(r"^\s*\|\s*album\s*=\s*(.+)$", tx, re.M)
            o["wiki_album"] = re.sub(r"''+|\[\[(?:[^\]|]+\|)?|\]\]", "", al[0]).strip()[:80] if al else None
            lead = re.sub(r"\s+", " ", re.sub(r"<ref.*?(</ref>|/>)|\{\{[^{}]*\}\}", "", tx.split("\n==")[0]))
            m = re.search(r"[^.]*\breleased\b[^.]*\.", lead)
            o["wiki_lead_release_sentence"] = re.sub(r"\[\[(?:[^\]|]+\|)?([^\]]+)\]\]", r"\1", m.group(0)).replace("'''", "").replace("''", "")[:300] if m else None
    if o.get("wiki_released_first_infobox") and isinstance(o["release_date_auto"], str):
        o["auto_minus_wiki_days"] = (pd.Timestamp(o["release_date_auto"]) - pd.Timestamp(o["wiki_released_first_infobox"])).days
    rows.append(o)
    print(o["key"], "|", o.get("wiki_page"), "|", o.get("wiki_released_all"), "| auto", o["release_date_auto"], flush=True)
H = pd.DataFrame(rows)
H.to_csv(CAL / OUT, index=False, encoding="utf-8")
print("pages found", int(H.wiki_page.notna().sum()), "of", len(H), "| with infobox date", int(H.get("wiki_released_first_infobox", pd.Series(dtype=str)).notna().sum()))
