"""G14 step 4: fetch Wikipedia pages through the MediaWiki API (wikitext for all, rendered HTML for album lists).
Cached in data_ext/calendar/raw/wiki/. Writes raw/wiki_index.csv (title, resolved title, revid, timestamp, bytes, missing).
Re-run to refresh: delete the cached file(s) of the page(s) you want to re-pull (album lists change daily)."""
import json, sys
import pandas as pd
from g14_common import *

API = "https://en.wikipedia.org/w/api.php"
GAP = 1.5

ALBUM_LISTS = ["List of 2025 albums", "List of 2025 albums (January–June)", "List of 2025 albums (July–December)",
               "List of 2026 albums", "List of 2026 albums (January–June)", "List of 2026 albums (July–December)",
               "List of 2027 albums"]
# (title, catalyst type, short name)
EVENT_PAGES = [
    ("2025 in American music", "year_page", ""), ("2026 in American music", "year_page", ""), ("2027 in American music", "year_page", ""),
    ("68th Annual Grammy Awards", "award_show", "Grammy Awards 2026"),
    ("69th Annual Grammy Awards", "award_show", "Grammy Awards 2027"),
    ("2026 MTV Video Music Awards", "award_show", "MTV VMAs 2026"),
    ("American Music Awards of 2026", "award_show", "American Music Awards 2026"),
    ("2025 MTV Europe Music Awards", "award_show", "MTV EMAs 2025"),
    ("2026 MTV Europe Music Awards", "award_show", "MTV EMAs 2026"),
    ("Brit Awards 2026", "award_show", "BRIT Awards 2026"),
    ("59th Annual Country Music Association Awards", "award_show", "CMA Awards 2025"),
    ("60th Annual Country Music Association Awards", "award_show", "CMA Awards 2026"),
    ("61st Academy of Country Music Awards", "award_show", "ACM Awards 2026"),
    ("2026 iHeartRadio Music Awards", "award_show", "iHeartRadio Music Awards 2026"),
    ("BET Awards 2026", "award_show", "BET Awards 2026"),
    ("26th Annual Latin Grammy Awards", "award_show", "Latin Grammys 2025"),
    ("27th Annual Latin Grammy Awards", "award_show", "Latin Grammys 2026"),
    ("98th Academy Awards", "award_show", "Academy Awards 2026"),
    ("83rd Golden Globe Awards", "award_show", "Golden Globes 2026"),
    ("84th Golden Globe Awards", "award_show", "Golden Globes 2027"),
    ("2026 Billboard Music Awards", "award_show", "Billboard Music Awards 2026"),
    ("2025 Billboard Music Awards", "award_show", "Billboard Music Awards 2025"),
    ("2026 Billboard Latin Music Awards", "award_show", "Billboard Latin Music Awards 2026"),
    ("2025 MAMA Awards", "award_show", "MAMA Awards 2025"),
    ("2026 MAMA Awards", "award_show", "MAMA Awards 2026"),
    ("2026 Kids' Choice Awards", "award_show", "Kids' Choice Awards 2026"),
    ("Super Bowl LX halftime show", "super_bowl_halftime", "Super Bowl LX halftime show"),
    ("Super Bowl LXI halftime show", "super_bowl_halftime", "Super Bowl LXI halftime show"),
    ("Coachella 2026", "festival", "Coachella 2026"),
    ("Coachella 2027", "festival", "Coachella 2027"),
    ("Lollapalooza 2026", "festival", "Lollapalooza 2026"),
    ("Glastonbury Festival 2026", "festival", "Glastonbury 2026"),
    ("Eurovision Song Contest 2026", "festival", "Eurovision 2026"),
    ("2026 FIFA World Cup", "sports_event", "FIFA World Cup 2026"),
    ("Michael (2026 film)", "film_series_release", "Michael (Michael Jackson biopic)"),
    ("Wicked: For Good", "film_series_release", "Wicked: For Good"),
    ("Stranger Things season 5", "film_series_release", "Stranger Things season 5"),
    ("KPop Demon Hunters", "film_series_release", "KPop Demon Hunters"),
    ("KPop Demon Hunters (soundtrack)", "film_series_release", "KPop Demon Hunters soundtrack"),
    ("Grand Theft Auto VI", "film_series_release", "Grand Theft Auto VI"),
    ("Spotify Wrapped", "platform_event", "Spotify Wrapped"),
    ("Macy's Thanksgiving Day Parade", "tv_event", "Macy's Thanksgiving Day Parade"),
    ("Dick Clark's New Year's Rockin' Eve", "tv_event", "New Year's Rockin' Eve"),
]


def fetch_wikitext(title):
    j, fc = cached_json("wiki", "wt_" + title, API, {"action": "query", "prop": "revisions", "rvprop": "ids|timestamp|content", "rvslots": "main",
                                                      "redirects": 1, "titles": title, "format": "json", "formatversion": 2}, min_gap=GAP)
    if not j:
        return None
    pg = j["query"]["pages"][0]
    if pg.get("missing") or "revisions" not in pg:
        return dict(title=title, resolved=pg.get("title"), missing=True)
    rv = pg["revisions"][0]
    return dict(title=title, resolved=pg["title"], missing=False, revid=rv["revid"], timestamp=rv["timestamp"], text=rv["slots"]["main"]["content"])


def fetch_html(title):
    j, fc = cached_json("wiki", "html_" + title, API, {"action": "parse", "page": title, "prop": "text|revid", "redirects": 1,
                                                        "format": "json", "formatversion": 2}, min_gap=GAP)
    if not j or "parse" not in j:
        return None
    return dict(title=j["parse"]["title"], revid=j["parse"]["revid"], html=j["parse"]["text"])


if __name__ == "__main__":
    extra = sys.argv[1:]
    rows = []
    for t in ALBUM_LISTS + [e[0] for e in EVENT_PAGES] + extra:
        w = fetch_wikitext(t)
        if w is None:
            rows.append(dict(title=t, missing=True, note="fetch failed"))
            print("FAIL", t, flush=True)
            continue
        is_redirect_stub = (not w["missing"]) and len(w["text"]) < 400
        rows.append(dict(title=t, resolved=w.get("resolved"), missing=w["missing"], revid=w.get("revid"), timestamp=w.get("timestamp"),
                         n_chars=len(w.get("text", "")), kind="album_list" if t in ALBUM_LISTS else "event"))
        print(("MISSING " if w["missing"] else "ok      ") + t, "->", w.get("resolved"), w.get("revid"), w.get("timestamp"), len(w.get("text", "")), flush=True)
        if t in ALBUM_LISTS and not w["missing"] and len(w["text"]) > 5000:
            h = fetch_html(t)
            print("   html", None if h is None else (h["revid"], len(h["html"])), flush=True)
    pd.DataFrame(rows).to_csv(RAW / "wiki_index.csv", index=False, encoding="utf-8")
