"""G14 step 8: build data_ext/calendar/catalysts.csv (2025-10-01 .. 2027-01-31) and album_releases_wiki.csv (full list).
Inputs (all cached, no network): Wikipedia album lists (rendered HTML), Wikipedia event pages (wikitext infobox dates),
Wikipedia year pages (notable events / deaths), list snapshots (first-listed date), releases.csv, artist_albums_itunes.csv,
spotify_daily.csv (observed holiday-season boundaries)."""
import io, re, json, datetime as dt
import pandas as pd, numpy as np
from bs4 import BeautifulSoup
from g14_common import *
from g14_common import _SPLIT
from g14_04_wiki_fetch import ALBUM_LISTS, EVENT_PAGES, fetch_wikitext, fetch_html
import g14_05_wiki_snapshots as snapmod

W0, W1 = "2025-10-01", "2027-02-28"   # requested window ends 2027-01-31; Feb 2027 kept for the Grammys / Super Bowl
W1_REQ = "2027-01-31"
TODAY = dt.date.today().isoformat()
HOLDOUT_START = "2026-11-13"
MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                                      "November", "December"], 1)}
WURL = "https://en.wikipedia.org/wiki/"


def wurl(title, revid=None):
    t = title.replace(" ", "_")
    return f"https://en.wikipedia.org/w/index.php?title={t}&oldid={int(revid)}" if revid and not pd.isna(revid) else WURL + t


# ---------------- artist tiers ----------------
U = pd.read_csv(CAL / "song_universe.csv")
core = U[(U.in_polymarket == True) | (U.in_spotify_top10 == True) | (U.in_hot100_top10 == True)]
sp = pd.read_csv(REPO / "YoutubeSpotify-data/spotify_daily.csv", encoding="utf-8-sig", parse_dates=["date"])
h = pd.read_csv(ST / "data_ext/probe_billboard/hot100_weekly_2025-10_to_2026-11.csv")
TIER, DISPLAY = {}, {}


def add_tier(names, t):
    for nm in names:
        if not isinstance(nm, str):
            continue
        for part in [primary_artist(nm)] + [x.strip() for x in re.split(_SPLIT, nm)]:
            k = nkey(part)
            if len(k) >= 2 and (k not in TIER or t < TIER[k]):
                TIER[k] = t
                DISPLAY[k] = part


add_tier(list(sp.artist.unique()) + list(h.artist.unique()), "C")
add_tier(list(sp[sp["rank"] <= 50].artist.unique()) + list(h[h.this_week <= 40].artist.unique()), "B")
add_tier(list(core.primary_artist.unique()), "A")
for bad in ("various", "variousartists", "cast", "the", "soundtrack", "originalcast"):
    TIER.pop(bad, None)
print("artist keys by tier:", pd.Series(TIER).value_counts().to_dict())


def match_artists(text):
    """artist cell / free text -> list of (display, tier) for chart artists named in it"""
    parts = [text] + [x.strip() for x in re.split(_SPLIT + r"| \+ | / ", str(text))]
    out = {}
    for p in parts:
        k = nkey(p)
        if k in TIER:
            out[DISPLAY[k]] = TIER[k]
    return out


def week_keys(d):
    """Spotify tracking week (Fri..Thu) containing date d, and the Hot 100 chart date built from that week"""
    d = pd.Timestamp(d)
    thu = d + pd.Timedelta(days=(3 - d.day_of_week) % 7)
    return thu.date().isoformat(), (thu + pd.Timedelta(days=9)).date().isoformat()


CAT = []


def add(date, type_, name, artists="", songs="", tier="", detail="", source="", url="", revid=None, rev_ts=None, date_end=None,
        date_quality="exact", **kw):
    CAT.append(dict(date=date, date_end=date_end or date, type=type_, name=name, artists_affected=artists, songs_affected=songs, artist_tier=tier,
                    detail=detail, source=source, source_url=url, source_revid=revid, source_rev_timestamp=rev_ts, date_quality=date_quality, **kw))


# ---------------- A. Wikipedia album lists ----------------
alb = []
for t in ALBUM_LISTS:
    w = fetch_wikitext(t)
    if not w or w["missing"] or len(w["text"]) < 5000:
        continue
    hh = fetch_html(t)
    soup = BeautifulSoup(hh["html"], "lxml")
    for tb in soup.find_all("table", class_="wikitable"):
        cap = tb.find("caption")
        cap = cap.get_text(" ", strip=True) if cap else ""
        m = re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December) (20\d\d)", cap)
        yr_only = re.search(r"sometime in (20\d\d)|(20\d\d)", cap)
        try:
            df = pd.read_html(io.StringIO(str(tb)))[0]
        except Exception:
            continue
        # locate header row
        hdr = None
        for i in range(min(4, len(df))):
            vals = [str(x) for x in df.iloc[i].tolist()]
            if "Artist" in vals and "Album" in vals:
                hdr = i
                break
        if hdr is None:
            if list(map(str, df.columns))[:3] and "Artist" in list(map(str, df.columns)):
                pass
            else:
                continue
        else:
            df.columns = [str(x) for x in df.iloc[hdr].tolist()]
            df = df.iloc[hdr + 1:]
        df.columns = [re.sub(r"\[.*?\]", "", str(c)).strip() for c in df.columns]
        dcol = next((c for c in df.columns if c.lower().startswith("release")), None)
        for r in df.to_dict("records"):
            art, album = r.get("Artist"), r.get("Album")
            if not isinstance(art, str) or not isinstance(album, str) or art == "Artist":
                continue
            date, dq = None, "unscheduled"
            raw = str(r.get(dcol)) if dcol else ""
            mm = re.match(r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2})", raw)
            if mm and (m or yr_only):
                year = int(m.group(2)) if m else int(yr_only.group(1) or yr_only.group(2))
                date, dq = f"{year}-{MONTHS[mm.group(1)]:02d}-{int(mm.group(2)):02d}", "exact"
            alb.append(dict(release_date=date, release_date_raw=raw, artist=re.sub(r"\[.*?\]", "", art).strip(), album=re.sub(r"\[.*?\]", "", album).strip(),
                            genre=r.get("Genre"), label=r.get("Label"), table_caption=cap, date_quality=dq, source_page=hh["title"], source_revid=hh["revid"],
                            source_rev_timestamp=w["timestamp"]))
ALB = pd.DataFrame(alb)
mt = ALB.artist.map(match_artists)
ALB["chart_artists"] = mt.map(lambda d: "; ".join(d.keys()))
ALB["artist_tier"] = mt.map(lambda d: min(d.values()) if d else "")
ALB["release_dow"] = pd.to_datetime(ALB.release_date, errors="coerce").dt.day_name().str[:3]
ALB["is_upcoming"] = ALB.release_date.fillna("9999") > TODAY
ALB["source"] = "wikipedia_album_list"
ALB["source_url"] = [wurl(p, r) for p, r in zip(ALB.source_page, ALB.source_revid)]

# first-listed snapshot (point-in-time bound)
snaps = []
for T in snapmod.snap_dates():
    for p in snapmod.PAGES:
        cp = cache_path("wiki", f"snap_{p}_{T}")
        if cp.exists():
            j = json.loads(cp.read_text(encoding="utf-8"))
            pg = j["query"]["pages"][0]
            if pg.get("revisions"):
                snaps.append((str(T), p, nkey(pg["revisions"][0]["slots"]["main"]["content"])))
snap_dates_avail = sorted(set(s[0] for s in snaps))
print("snapshots available:", len(snaps), "pages over", len(snap_dates_avail), "dates")


def first_listed(artist, album):
    ka, kb = nkey(artist), nkey(album)
    if len(kb) < 3 or not snaps:
        return None
    for T, p, txt in sorted(snaps):
        i = txt.find(kb)
        while i >= 0:
            if ka[:12] in txt[max(0, i - 400):i + 200]:
                return T
            i = txt.find(kb, i + 1)
    return None


sel = ALB.artist_tier.isin(["A", "B", "C"]) & (ALB.release_date.fillna("9999") >= W0)
ALB["first_listed_snapshot"] = None
ALB.loc[sel, "first_listed_snapshot"] = [first_listed(a, b) for a, b in zip(ALB.artist[sel], ALB.album[sel])]
ALB["listed_lead_days"] = (pd.to_datetime(ALB.release_date, errors="coerce") - pd.to_datetime(ALB.first_listed_snapshot, errors="coerce")).dt.days
ALB.to_csv(CAL / "album_releases_wiki.csv", index=False, encoding="utf-8")
inw = ALB[(ALB.release_date.fillna("") >= W0) & (ALB.release_date.fillna("") <= W1)]
print("wiki album rows", len(ALB), "| dated in window", len(inw), "| tiers in window", inw.artist_tier.replace("", "none").value_counts().to_dict(),
      "| unscheduled/TBA rows", int((ALB.date_quality == "unscheduled").sum()))
for r in inw[inw.artist_tier != ""].to_dict("records"):
    fl = r["first_listed_snapshot"]
    add(r["release_date"], "album_release_friday" if r["release_dow"] == "Fri" else "album_release_other_day", f"{r['artist']} - {r['album']}",
        artists=r["chart_artists"], tier=r["artist_tier"], detail=f"genre={r['genre']}; label={r['label']}", source="wikipedia_album_list",
        url=r["source_url"], revid=r["source_revid"], rev_ts=r["source_rev_timestamp"], first_listed_snapshot=fl,
        first_listed_note=("already listed at earliest snapshot" if fl == (snap_dates_avail[0] if snap_dates_avail else None) else ""))

# ---------------- B. song releases of universe songs + iTunes deluxe / remix drops ----------------
if (CAL / "releases.csv").exists():
    R = pd.read_csv(CAL / "releases.csv")
    Rn = R[(R.release_date.fillna("") >= W0) & (R.release_date.fillna("") <= W1) & (R.key == R.canonical_key)]
    for (d, a), g in Rn.groupby(["release_date", "primary_artist"]):
        tier = TIER.get(nkey(a), "C")
        albs = sorted(set(x for x in g.album_name.dropna()))
        add(d, "song_release", f"{a}: {len(g)} tracked song(s) released", artists=a, songs="; ".join(g.title), tier=tier,
            detail=f"albums={albs}; n_polymarket_contenders={int((g.in_polymarket == True).sum())}; confidence={sorted(set(g.confidence))}; "
                   f"vote_split_tracks_same_day={len(g)}",
            source="releases.csv (" + ",".join(sorted(set(g.release_date_source.dropna()))) + ")",
            url=str(g.itunes_url.dropna().iloc[0]) if g.itunes_url.notna().any() else "", date_quality="exact" if (g.confidence == "high").all() else "source_date_unconfirmed")
    if "single_release_date" in R.columns:
        Rs_ = R[R.single_release_date.notna() & (R.key == R.canonical_key)]
        for r in Rs_.to_dict("records"):
            if W0 <= str(r["single_release_date"]) <= W1:
                add(r["single_release_date"], "single_promotion", f"{r['primary_artist']} - {r['title']}: promoted to single / radio",
                    artists=r["primary_artist"], songs=r["title"], tier="A", detail=str(r["hand_check_note"]), source="wikipedia_song_page (hand check)",
                    url=str(r["hand_check_url"]))
    ST_RE = re.compile(r"soundtrack|motion picture|original score|the album\)?$|from the .*(film|series)|world cup", re.I)
    Rs = R[R.album_name.fillna("").map(lambda x: bool(ST_RE.search(x))) & (R.album_release_date.fillna("") >= W0) & (R.album_release_date.fillna("") <= W1)]
    for (an, ad), g in Rs.groupby(["album_name", "album_release_date"]):
        add(ad, "soundtrack_release", an, artists="; ".join(sorted(set(g.primary_artist))), songs="; ".join(g.title), tier="A",
            detail="album of tracked song(s), album name matches a soundtrack keyword; date = album release date in " + ",".join(sorted(set(g.album_source.dropna()))),
            source="releases.csv", url=str(g.itunes_url.dropna().iloc[0]) if g.itunes_url.notna().any() else "", date_quality="source_date_unconfirmed")
DELUXE_RE = re.compile(r"deluxe|expanded|extended|bonus|anniversary|encore|complete|edition|track by track|\+|reissue|remaster", re.I)
REMIX_RE = re.compile(r"remix|sped up|slowed|mixes|acoustic|version\)", re.I)
LIVE_RE = re.compile(r"\blive\b|sessions?\b|concert|tour", re.I)
CATALOG_COMP_RE = re.compile(r"christmas|hits|best of|essential|collection|playlist|classic|for fall|for summer|for winter|for spring|karaoke|instrumental", re.I)
if (CAL / "artist_albums_itunes.csv").exists():
    A = pd.read_csv(CAL / "artist_albums_itunes.csv")
    A = A[(A.release_date.fillna("") >= W0) & (A.release_date.fillna("") <= W1)]
    wiki_keys = set(nkey(a) + "|" + nkey(b) for a, b in zip(ALB.artist, ALB.album))
    core_titles = {}
    for a_, t_ in zip(core.primary_artist, core.key):
        core_titles.setdefault(nkey(a_), set()).add(t_.split("|")[0].split("~")[0])
    n_it = {"kept": 0, "dropped_other_artist": 0, "dropped_minor": 0, "dropped_in_wiki": 0}
    for r in A.to_dict("records"):
        nm = str(r["collection_name"])
        ntr = int(r["track_count"] or 0)
        pk = nkey(r["primary_artist"])
        if not nkey(str(r["collection_artist"])).startswith(pk):       # collections where our artist is only a guest
            n_it["dropped_other_artist"] += 1
            continue
        base = tkey(re.sub(r" - (Single|EP)$", "", nm)).split("~")[0]
        songs = ""
        if REMIX_RE.search(nm) and ntr <= 4:
            # alternate version / remix single: keep only when it is a version of a tracked song by the same artist
            hit = [t for t in core_titles.get(pk, ()) if t and t == base]
            if not hit:
                n_it["dropped_minor"] += 1
                continue
            ty = "remix_or_alt_version_drop"
            songs = "; ".join(core[(core.primary_artist.map(nkey) == pk) & core.key.map(lambda k: k.split("|")[0].split("~")[0] in hit)].title.unique())
        elif DELUXE_RE.search(nm) and ntr >= 5:
            ty = "deluxe_edition_drop"
        elif LIVE_RE.search(nm) and ntr >= 5:
            ty = "live_album_release"
        elif ntr >= 7 and not CATALOG_COMP_RE.search(nm):
            if pk + "|" + nkey(nm) in wiki_keys:
                n_it["dropped_in_wiki"] += 1
                continue
            ty = "album_release_itunes_only"
        else:
            n_it["dropped_minor"] += 1
            continue
        n_it["kept"] += 1
        add(r["release_date"], ty, f"{r['primary_artist']} - {nm}", artists=r["primary_artist"], songs=songs, tier="A",
            detail=f"tracks={ntr}; type inferred from the collection name by regex", source="itunes_lookup_artist_albums", url=r["url"],
            date_quality="itunes_date (often the eve of a Friday release)")
    print("iTunes artist collections in window:", len(A), n_it)

# ---------------- C. scheduled events (dates parsed from the Wikipedia infobox) ----------------
def parse_date_field(v):
    """-> (start, end) ISO or (None, None)"""
    v = re.sub(r"<ref.*?(</ref>|/>)", "", v)
    m = re.search(r"\{\{\s*[Ss]tart and end dates?\|(\d{4})\|(\d{1,2})\|(\d{1,2})\|(\d{4})\|(\d{1,2})\|(\d{1,2})", v)
    if m:
        a = list(map(int, m.groups()))
        return f"{a[0]}-{a[1]:02d}-{a[2]:02d}", f"{a[3]}-{a[4]:02d}-{a[5]:02d}"
    m = re.search(r"\{\{\s*(?:[Ss]tart date|[Ff]ilm date|[Ee]nd date)[^|]*\|(\d{4})\|(\d{1,2})\|(\d{1,2})", v)
    if m:
        a = list(map(int, m.groups()))
        return f"{a[0]}-{a[1]:02d}-{a[2]:02d}", None
    m = re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2})(?:\s*[–-]\s*(\d{1,2}))?, (20\d\d)", v)
    if m:
        s = f"{m.group(4)}-{MONTHS[m.group(1)]:02d}-{int(m.group(2)):02d}"
        e = f"{m.group(4)}-{MONTHS[m.group(1)]:02d}-{int(m.group(3)):02d}" if m.group(3) else None
        return s, e
    m = re.search(r"(\d{1,2}) (January|February|March|April|May|June|July|August|September|October|November|December) (20\d\d)", v)
    if m:
        return f"{m.group(3)}-{MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}", None
    m = re.search(r"(20\d\d)-(\d\d)-(\d\d)", v)
    if m:
        return m.group(0), None
    return None, None


def linked_chart_artists(text, tiers=("A", "B")):
    out = {}
    for m in re.finditer(r"\[\[([^\]|#]+)(?:\|([^\]]+))?\]\]", text):
        for cand in (m.group(1), m.group(2) or ""):
            k = nkey(re.sub(r"\s*\(.*?\)$", "", cand))
            if k in TIER and TIER[k] in tiers:
                out[DISPLAY[k]] = TIER[k]
    return out


def sections(tx):
    """yield (heading, body); lead has heading ''"""
    parts = re.split(r"^(==+[^=\n]+==+)\s*$", tx, flags=re.M)
    yield "", parts[0]
    for i in range(1, len(parts) - 1, 2):
        yield parts[i].strip("= ").strip(), parts[i + 1]


def event_artists(tx):
    perf, lead = {}, {}
    for hd, body in sections(tx):
        if hd == "":
            lead = linked_chart_artists(body)
        elif re.search(r"perform|line-?up|headlin|set ?list|musical guests|presenters and performers", hd, re.I):
            perf.update(linked_chart_artists(body))
    return lead, perf


# which infobox field carries the public date, per page (first match wins); extra dated sub-events are listed explicitly
EVENT_FIELDS = {"Michael (2026 film)": [("released", "premiere")], "Wicked: For Good": [("released", "premiere")],
                "KPop Demon Hunters": [("released", None)],
                "Grand Theft Auto VI": [("released", None)]}
SKIP_GENERIC = {"2025 MTV Europe Music Awards", "84th Golden Globe Awards", "Glastonbury Festival 2026", "Spotify Wrapped", "Macy's Thanksgiving Day Parade",
                "Dick Clark's New Year's Rockin' Eve", "KPop Demon Hunters (soundtrack)", "2026 FIFA World Cup", "Eurovision Song Contest 2026",
                "Stranger Things season 5"}
ev_missing = []
for title, ty, nm in EVENT_PAGES:
    if ty == "year_page":
        continue
    w = fetch_wikitext(title)
    if not w or w["missing"]:
        ev_missing.append(title + " (page missing)")
        continue
    if title in SKIP_GENERIC:
        continue
    tx = w["text"]
    fields = re.findall(r"^\s*\|\s*(date|dates|released|first_aired|last_aired)\s*=\s*(.+)$", tx, re.M)
    lead, perf = event_artists(tx)
    arts = {**lead, **perf}
    for hm_ in re.finditer(r"^\s*\|\s*(headliner|guests|host)\s*=\s*(.+(?:\n\*.+)*)", tx, re.M):
        arts.update(linked_chart_artists(hm_.group(2), tiers=("A", "B", "C")))
    basis = "wikilinks to chart artists in the lead, infobox headliner/guests and performers/lineup sections (mention-based, not a verified performer list)"
    got = False
    for want, label in EVENT_FIELDS.get(title, [("date", None), ("released", None)]):
        for k, v in fields:
            if k != want:
                continue
            s, e = parse_date_field(v)
            if not s:
                continue
            # film pages: {{Film date|premiere...|general release}} -> also take the last date in the template
            alld = re.findall(r"\|(\d{4})\|(\d{1,2})\|(\d{1,2})", v)
            dates = [(s, e, label)]
            if ty == "film_series_release" and len(alld) > 1:
                y, mo, d_ = map(int, alld[-1])
                dates = [(s, None, "premiere"), (f"{y}-{mo:02d}-{d_:02d}", None, "general release (last date in infobox)")]
            for s_, e_, lab in dates:
                add(s_, ty, nm + (f" ({lab})" if lab else ""), artists="; ".join(sorted(arts)), tier=min(arts.values()) if arts else "",
                    detail=f"artists from {basis}; infobox field '{k}'", source="wikipedia_event_page", url=wurl(w["resolved"], w["revid"]),
                    revid=w["revid"], rev_ts=w["timestamp"], date_end=e_, date_quality="exact" if not e_ else "range")
            got = True
            break
        if got and title not in EVENT_FIELDS:
            break
    if not got:
        ev_missing.append(title + " (no parseable date)")
print("event pages without a usable date:", ev_missing)

# sub-events with dates stated in the page text (regex-extracted, printed for review)
def find_dates_near(title, pattern, name, ty, artists="", songs="", maxn=3):
    w = fetch_wikitext(title)
    if not w or w["missing"]:
        return
    seen = set()
    for m in re.finditer(pattern, w["text"]):
        s, e = parse_date_field(m.group(0))
        if s and W0 <= s <= W1 and s not in seen and len(seen) < maxn:
            seen.add(s)
            ctx = re.sub(r"\s+", " ", w["text"][max(0, m.start() - 120):m.end() + 60])
            add(s, ty, name, artists=artists, songs=songs, tier="A" if artists else "", detail="text match: ..." + ctx[:240] + "...",
                source="wikipedia_event_page_text", url=wurl(w["resolved"], w["revid"]), revid=w["revid"], rev_ts=w["timestamp"], date_quality="text_extracted")


w = fetch_wikitext("Stranger Things season 5")
if w and not w["missing"]:
    for pat, d_, lab in [("November 26, 2025", "2025-11-26", "volume 1 (4 episodes)"), ("December 25", "2025-12-25", "volume 2 (3 episodes)"),
                         ("December 31", "2025-12-31", "finale")]:
        i = w["text"].find(pat)
        if i >= 0:
            ctx = re.sub(r"\s+", " ", w["text"][max(0, i - 160):i + 60])
            add(d_, "film_series_release", f"Stranger Things season 5 {lab}", artists="Djo", songs="End of Beginning", tier="A",
                detail="song link is our annotation (Djo = cast member Joe Keery; the song charted through the season); text: ..." + ctx + "...",
                source="wikipedia_event_page_text", url=wurl(w["resolved"], w["revid"]), revid=w["revid"], rev_ts=w["timestamp"], date_quality="text_extracted")
w = fetch_wikitext("2026 FIFA World Cup")
if w and not w["missing"]:
    m = re.search(r"\|\s*dates\s*=\s*(June|July) (\d{1,2})\s*[–-]\s*(June|July) (\d{1,2})", w["text"])
    if m:
        add(f"2026-{MONTHS[m.group(1)]:02d}-{int(m.group(2)):02d}", "sports_event", "FIFA World Cup 2026", detail="infobox field 'dates' (year from page title)",
            source="wikipedia_event_page", url=wurl(w["resolved"], w["revid"]), revid=w["revid"], rev_ts=w["timestamp"],
            date_end=f"2026-{MONTHS[m.group(3)]:02d}-{int(m.group(4)):02d}", date_quality="range")
find_dates_near("Eurovision Song Contest 2026", r"\d{1,2} May 2026|May \d{1,2}, 2026", "Eurovision Song Contest 2026 show", "festival", maxn=3)
find_dates_near("KPop Demon Hunters (soundtrack)", r"\{\{Start date\|2025\|1[0-2]\|\d+\}\}", "KPop Demon Hunters soundtrack re-release / deluxe", "deluxe_edition_drop",
                artists="HUNTR/X", songs="Golden")

# ---------------- D. year pages: notable events and deaths that name chart artists ----------------
def clean_wt(s):
    s = re.sub(r"<ref[^>]*?/>", "", s)
    s = re.sub(r"<ref.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^\]|]+\|)?([^\]]+)\]\]", r"\1", s)
    return re.sub(r"''+", "", s).strip()


for yp, year in [("2025 in American music", 2025), ("2026 in American music", 2026), ("2027 in American music", 2027)]:
    w = fetch_wikitext(yp)
    if not w or w["missing"]:
        continue
    cur_sec, cur_month, cur_day = "", None, None
    for line in w["text"].split("\n"):
        hm = re.match(r"^(==+)\s*([^=]+?)\s*=+\s*$", line)
        if hm:
            if len(hm.group(1)) == 2:
                cur_sec, cur_month = hm.group(2), None
            elif hm.group(2) in MONTHS:
                cur_month = MONTHS[hm.group(2)]
            cur_day = None
            continue
        if cur_sec == "Notable events" and cur_month and line.startswith("*"):
            dm = re.match(r"^\*\s*(\d{1,2})(?:\s*[–-]\s*\d{1,2})?\s*[–-]\s*(.*)$", line)
            if dm:
                cur_day, body = int(dm.group(1)), dm.group(2)
            elif line.startswith("**") and cur_day:
                body = line.lstrip("* ")
            else:
                continue
            arts = linked_chart_artists(body, tiers=("A", "B", "C"))
            if not arts:
                continue
            date = f"{year}-{cur_month:02d}-{cur_day:02d}"
            if not (W0 <= date <= W1):
                continue
            txt = clean_wt(body)
            ty = "artist_death" if re.search(r"\bdied\b|\bdeath of\b", txt) and not re.search(r"since the death", txt) else \
                "album_release_note" if re.search(r"released (his|her|their|its) |released the|released a ", txt) else "news_event"
            add(date, ty, txt[:140], artists="; ".join(sorted(arts)), tier=min(arts.values()), detail=txt[:600], source="wikipedia_year_page",
                url=wurl(w["resolved"], w["revid"]), revid=w["revid"], rev_ts=w["timestamp"])
        if cur_sec == "Deaths" and line.startswith("*"):
            dm = re.match(r"^\*\s*(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2})\s*[–-]\s*(.*)$", line)
            if not dm:
                continue
            date = f"{year}-{MONTHS[dm.group(1)]:02d}-{int(dm.group(2)):02d}"
            first_link = re.match(r"\s*\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", dm.group(3))
            if not first_link or not (W0 <= date <= W1):
                continue
            arts = linked_chart_artists(dm.group(3), tiers=("A", "B", "C"))
            if arts:
                txt = clean_wt(dm.group(3))
                tgt = first_link.group(1)
                own = nkey(re.sub(r"\s*\(.*?\)$", "", tgt)) in TIER
                qual = re.search(r"\((.*?)\)$", tgt)
                dq = "exact" if (own and not (qual and not re.search(r"singer|musician|rapper|band|group|entertainer", qual.group(1)))) else "artist_match_unverified"
                add(date, "artist_death", "Death: " + txt[:120], artists="; ".join(sorted(arts)), tier=min(arts.values()), detail=txt[:400] +
                    ("" if dq == "exact" else " [name-based match: the deceased may be a band member, collaborator or a namesake of the chart artist]"),
                    source="wikipedia_year_page_deaths", url=wurl(w["resolved"], w["revid"]), revid=w["revid"], rev_ts=w["timestamp"], date_quality=dq)

# ---------------- E. calendar holidays (computed) ----------------
def nth_weekday(year, month, weekday, n):
    d = dt.date(year, month, 1)
    d += dt.timedelta(days=(weekday - d.weekday()) % 7 + 7 * (n - 1))
    return d


HOL_URL = {"Halloween": "Halloween", "Thanksgiving (US)": "Thanksgiving_(United_States)", "Black Friday": "Black_Friday_(shopping)",
           "Christmas Eve": "Christmas_Eve", "Christmas Day": "Christmas", "New Year's Eve": "New_Year%27s_Eve", "New Year's Day": "New_Year%27s_Day",
           "Valentine's Day": "Valentine%27s_Day", "Independence Day (US)": "Independence_Day_(United_States)", "Easter Sunday": "Easter",
           "Memorial Day (US)": "Memorial_Day", "Labor Day (US)": "Labor_Day"}
hol = []
for y in (2025, 2026):
    tg = nth_weekday(y, 11, 3, 4)
    hol += [(dt.date(y, 10, 31), "Halloween", "holiday", "Halloween catalogue peak (Thriller, Monster Mash, Ghostbusters, This Is Halloween ...)"),
            (dt.date(y, 11, 1), "Holiday season start (Nov 1)", "holiday_season_boundary", "day after Halloween: Christmas catalogue starts re-entering the daily chart"),
            (tg, "Thanksgiving (US)", "holiday", "4th Thursday of November; also the last day of a Spotify tracking week"),
            (tg + dt.timedelta(days=1), "Black Friday", "holiday_season_boundary", "first Friday after Thanksgiving: Christmas streams step up; start of a tracking week"),
            (dt.date(y, 12, 1), "December 1", "holiday_season_boundary", "Christmas ramp accelerates"),
            (dt.date(y, 12, 24), "Christmas Eve", "holiday", "seasonal peak day for Christmas catalogue"),
            (dt.date(y, 12, 25), "Christmas Day", "holiday", "seasonal peak; in 2025 the last day of the tracking week ending Thu 2025-12-25"),
            (dt.date(y, 12, 26), "Holiday season end (Dec 26)", "holiday_season_boundary", "Christmas catalogue collapses from this day"),
            (dt.date(y, 12, 31), "New Year's Eve", "holiday", "party catalogue day"),
            (dt.date(y + 1, 1, 1), "New Year's Day", "holiday", "low-volume day; first chart day of the year")]
hol += [(dt.date(2026, 2, 14), "Valentine's Day", "holiday", "love-song catalogue day"), (dt.date(2026, 4, 5), "Easter Sunday", "holiday", "Western Easter 2026"),
        (dt.date(2026, 5, 25), "Memorial Day (US)", "holiday", "last Monday of May"), (dt.date(2026, 7, 4), "Independence Day (US)", "holiday", "patriotic catalogue peak in the US"),
        (dt.date(2026, 9, 7), "Labor Day (US)", "holiday", "first Monday of September")]
for d, nm, ty, det in hol:
    base = nm.split(" (Nov")[0].split(" (Dec")[0]
    add(d.isoformat(), ty, nm, detail=det, source="computed_calendar_rule", url=WURL + HOL_URL.get(nm, "Christmas_and_holiday_season"), date_quality="computed")
# Spotify Wrapped: the page gives only a window
w = fetch_wikitext("Spotify Wrapped")
if w and not w["missing"]:
    for y in (2025, 2026):
        add(f"{y}-11-29", "platform_event", f"Spotify Wrapped {y} (release window)", detail="Wikipedia infobox: 'Released between November 29 and December 6'; exact day not in the page",
            source="wikipedia_event_page", url=wurl(w["resolved"], w["revid"]), revid=w["revid"], rev_ts=w["timestamp"], date_end=f"{y}-12-06", date_quality="window")

# ---------------- F. observed holiday-season boundaries from the Spotify Global daily file ----------------
HOLIDAY_RE = re.compile(r"christmas|santa|snow|jingle|sleigh|navidad|wonderful time of the year|underneath the tree|mistletoe|winter wonderland|"
                        r"holly jolly|rudolph|white christmas|run rudolph|deck the halls|silent night|merry|xmas|feliz navidad|driving home for|"
                        r"it's beginning to look|fairytale of new york|wonderful christmastime", re.I)
# the team file ends 2026-11-07; later days come from the G02 output when it is on disk (Global rows only)
spall = sp[["date", "rank", "title"]].assign(src="YoutubeSpotify-data/spotify_daily.csv")
g02p = ST / "data_ext/spotify/daily_recent_global_us.parquet"
if g02p.exists():
    g02 = pd.read_parquet(g02p)
    g02 = g02[g02.region == "Global"].assign(date=lambda x: pd.to_datetime(x.stream_date))
    g02 = g02[g02.date > sp.date.max()][["date", "rank", "title"]].assign(src="data_ext/spotify/daily_recent_global_us.parquet (G02)")
    spall = pd.concat([spall, g02], ignore_index=True)
spx_all = spall[spall.title.map(lambda t: bool(HOLIDAY_RE.search(str(t))))]
SEASONS = [("2025-26", "2025-10-15", "2026-01-15"), ("2026-27", "2026-10-15", "2027-01-15")]
for season_name, s0, s1 in SEASONS:
    spx = spx_all[(spx_all.date >= s0) & (spx_all.date <= s1)]
    if not len(spx):
        continue
    data_end = spall.date.max()
    in_progress = data_end < pd.Timestamp(s1)
    obs_src = "; ".join(sorted(spx.src.unique()))
    byday = spx.groupby("date").agg(n200=("title", "nunique"), n50=("rank", lambda x: int((x <= 50).sum())), n10=("rank", lambda x: int((x <= 10).sum())),
                                    top=("rank", "min"))
    season = byday

    def first_day(cond):
        x = season[cond(season)]
        return x.index.min() if len(x) else None

    def last_day(cond):
        x = season[cond(season)]
        return x.index.max() if len(x) else None
    marks = [("first holiday song in the daily top 200", first_day(lambda s: s.n200 >= 1)), ("first holiday song in the daily top 50", first_day(lambda s: s.n50 >= 1)),
             ("first holiday song in the daily top 10", first_day(lambda s: s.n10 >= 1)), ("first day a holiday song is #1", first_day(lambda s: s.top == 1)),
             ("first day holiday songs hold >=5 of the top 10", first_day(lambda s: s.n10 >= 5)),
             ("last day holiday songs hold >=5 of the top 10", last_day(lambda s: s.n10 >= 5)), ("last day a holiday song is #1", last_day(lambda s: s.top == 1)),
             ("last day a holiday song is in the top 10", last_day(lambda s: s.n10 >= 1)), ("last day a holiday song is in the top 50", last_day(lambda s: s.n50 >= 1))]
    for nm, d in marks:
        if d is not None and pd.notna(d):
            if in_progress and nm.startswith("last"):
                continue   # season still running: a "last day" would only be the end of the data
            songs = spx[(spx.date == d)].sort_values("rank").title.head(5).tolist()
            add(d.date().isoformat(), "holiday_season_boundary_observed", season_name + " season: " + nm, songs="; ".join(songs),
                detail="measured on the Spotify Global daily file with a title keyword filter; the file has partial-chart days, so 'first/last' can be off by a day or two"
                       + (f"; season in progress, data end {data_end.date()}" if in_progress else ""),
                source=obs_src, url="", date_quality="observed_from_chart")

# ---------------- assemble ----------------
C = pd.DataFrame(CAT)
C = C[(C.date >= W0) & (C.date <= W1)].copy()
wk = C.date.map(week_keys)
C["spotify_week_end_thu"] = wk.map(lambda x: x[0])
C["billboard_chart_date"] = wk.map(lambda x: x[1])
C["dow"] = pd.to_datetime(C.date).dt.day_name().str[:3]
C["is_upcoming"] = C.date > TODAY
C["in_holdout_period"] = C.date > HOLDOUT_START
C["in_requested_window"] = C.date <= W1_REQ
# a year-page "Notable events" row about the same death as a name-matched (unverified) Deaths row inherits the flag
unv = C[(C.type == "artist_death") & (C.date_quality == "artist_match_unverified")][["date", "artists_affected"]].drop_duplicates()
for d_, a_ in unv.itertuples(index=False):
    m_ = (C.date == d_) & (C.artists_affected == a_) & (C.source == "wikipedia_year_page") & C.type.isin(["artist_death", "news_event"])
    C.loc[m_, "date_quality"] = "artist_match_unverified"
C["quality_flag"] = np.where(C.date_quality == "exact", "ok", C.date_quality)
for c in ("first_listed_snapshot", "first_listed_note"):
    if c not in C.columns:
        C[c] = None
C = C.drop_duplicates(["date", "type", "name"]).sort_values(["date", "type", "artist_tier", "name"]).reset_index(drop=True)
C = C[["date", "date_end", "dow", "type", "name", "artists_affected", "songs_affected", "artist_tier", "detail", "source", "source_url", "source_revid",
       "source_rev_timestamp", "first_listed_snapshot", "first_listed_note", "date_quality", "quality_flag", "spotify_week_end_thu", "billboard_chart_date",
       "is_upcoming", "in_holdout_period", "in_requested_window"]]
C.to_csv(CAL / "catalysts.csv", index=False, encoding="utf-8")
print("\ncatalysts rows", len(C), "| date range", C.date.min(), C.date.max())
print(C.type.value_counts().to_string())
print("by tier:", C.artist_tier.replace("", "none").value_counts().to_dict())
print("with source_url:", int((C.source_url.fillna("") != "").sum()), "of", len(C))
up = C[C.is_upcoming]
print("\nupcoming (after today):", len(up), up.type.value_counts().to_dict())
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 400); pd.set_option("display.max_colwidth", 70)
print(up[up.artist_tier.isin(["A", "B"]) | ~up.type.str.startswith("album")][["date", "dow", "type", "name", "artists_affected", "artist_tier"]].to_string())
