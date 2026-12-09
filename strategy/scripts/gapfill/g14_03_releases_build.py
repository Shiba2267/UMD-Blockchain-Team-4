"""G14 step 3: build data_ext/calendar/releases.csv from the cached iTunes + MusicBrainz responses (no network).
One row per song key in song_universe.csv. Manual corrections are read from calendar/releases_manual_overrides.csv
(written by hand after the top-30 check; every override carries a source URL and a note)."""
import json, re, glob, datetime as dt
import pandas as pd, numpy as np
from g14_common import *
from g14_02_releases_fetch import it_matches, mb_matches

U = pd.read_csv(CAL / "song_universe.csv")
if "in_sp_top50_debut" not in U.columns:
    U["in_sp_top50_debut"] = False
VERSION_RE = re.compile(r"\b(live|instrumental|karaoke|cover|acoustic|track by track|remix|mix|version|edit|sped|slowed|demo|commentary|"
                        r"voice memo|a cappella|acapella|reprise|session|sessions|medley|from the vault)\b", re.I)
COMP_RE = re.compile(r"greatest hits|best of|essential|collection|anthology|now that|hits|playlist|christmas (album|favorites|classics)|"
                     r"gold|ultimate|definitive|karaoke|various|soundtrack to|super bowl", re.I)

# iTunes collection lookups
COLL = {}
for f in glob.glob(str(RAW / "itunes" / "lookup_*.json")):
    for r in json.loads(open(f, encoding="utf-8").read()).get("results", []):
        if r.get("wrapperType") == "collection":
            COLL[int(r["collectionId"])] = r


def d10(x):
    return x[:10] if isinstance(x, str) and len(x) >= 10 else None


def best_date(dates):
    """earliest date; a YYYY-01-01 placeholder loses to a real date in the same year"""
    ds = sorted(d for d in dates if d)
    if not ds:
        return None
    first = ds[0]
    if first.endswith("-01-01"):
        same = [d for d in ds if d[:4] == first[:4] and not d.endswith("-01-01")]
        if same:
            return same[0]
    return first


def itunes_pick(row):
    tq, aq, mt, must = song_query(row)
    cands = {}
    for v in "abcdef":
        p = cache_path("itunes", f"search_{row['key']}_{v}")
        if p.exists():
            for r in it_matches(json.loads(p.read_text(encoding="utf-8")), row, mt, must):
                cands[r["trackId"]] = r
    cands = list(cands.values())
    if not cands:
        return dict(n_itunes_matches=0)
    pa = akey(row["primary_artist"])

    def plain(r):
        if must:
            return True
        tn = r.get("trackName", "")
        extra = " ".join(re.findall(r"\((.*?)\)", tn) + re.findall(r"\[(.*?)\]", tn) + re.findall(r" - (.*)$", tn))
        return not VERSION_RE.search(extra)

    lead = [r for r in cands if nkey(r.get("artistName", "")).startswith(pa)] or cands
    pl = [r for r in lead if plain(r)] or lead
    date = best_date([d10(r.get("releaseDate")) for r in pl])
    ref = sorted(pl, key=lambda r: (d10(r.get("releaseDate")) != date, r.get("trackCount", 0)))[0]
    # album choice
    alb = []
    for r in pl:
        c = COLL.get(int(r.get("collectionId", 0)), {})
        cname = r.get("collectionName", "")
        cdate = d10(c.get("releaseDate")) or d10(r.get("releaseDate"))
        ntr = c.get("trackCount", r.get("trackCount", 0)) or 0
        va = (r.get("collectionArtistName") or c.get("artistName") or "").lower() == "various artists"
        alb.append(dict(name=cname, date=cdate, ntr=ntr, va=va, comp=bool(COMP_RE.search(cname)), cid=r.get("collectionId"),
                        has_lookup=bool(c), url=r.get("collectionViewUrl")))
    real = [a for a in alb if a["ntr"] >= 7 and not a["va"] and not a["comp"]]
    eps = [a for a in alb if 2 <= a["ntr"] < 7 and not a["va"] and not a["comp"] and not a["name"].endswith("- Single")]
    if real:
        a = sorted(real, key=lambda a: (a["date"] or "9999", a["ntr"], len(a["name"])))[0]
        atype = "album"
    elif eps:
        a = sorted(eps, key=lambda a: (a["date"] or "9999", a["ntr"]))[0]
        atype = "ep"
    else:
        a = sorted(alb, key=lambda a: (a["date"] or "9999", a["ntr"]))[0]
        atype = "single" if a["ntr"] <= 3 else "compilation_or_other"
    return dict(n_itunes_matches=len(cands), release_date_itunes=date, itunes_track_name=ref.get("trackName"), itunes_artist_name=ref.get("artistName"),
                itunes_track_id=ref.get("trackId"), itunes_artist_id=ref.get("artistId"), itunes_url=ref.get("trackViewUrl"),
                it_album_name=re.sub(r" - (Single|EP)$", "", a["name"]), it_album_date=a["date"], it_album_type=atype, it_album_tracks=a["ntr"],
                itunes_collection_id=a["cid"], it_album_date_from_lookup=a["has_lookup"])


def mb_pick(row):
    tq, aq, mt, must = song_query(row)
    cands = {}
    for v in "ac":
        p = cache_path("musicbrainz", f"rec_{row['key']}_{v}")
        if p.exists():
            for r in mb_matches(json.loads(p.read_text(encoding="utf-8")), row, mt, must):
                if r.get("score", 0) >= 85:
                    cands[r["id"]] = r
    cands = list(cands.values())
    fetched = any(cache_path("musicbrainz", f"rec_{row['key']}_{v}").exists() for v in "ac")
    if not cands:
        return dict(n_mb_matches=0, mb_fetched=fetched)

    def plain(r):
        txt = (r.get("disambiguation") or "") + " " + " ".join(re.findall(r"\((.*?)\)", r.get("title", "")))
        return must or not VERSION_RE.search(txt) or re.search(r"single version|album version", txt, re.I)

    pl = [r for r in cands if plain(r)] or cands
    full = [r.get("first-release-date") for r in pl if r.get("first-release-date") and len(r["first-release-date"]) == 10]
    part = [r.get("first-release-date") for r in pl if r.get("first-release-date") and len(r["first-release-date"]) < 10]
    date = best_date(full)
    prec = "day"
    if part and (date is None or min(part)[:4] < date[:4]):
        date, prec = min(part), "year_or_month"
    ref = sorted(pl, key=lambda r: (r.get("first-release-date") or "9999"))[0]
    albs = []
    for r in pl:
        for x in r.get("releases", []) or []:
            rg = x.get("release-group") or {}
            if rg.get("primary-type") == "Album" and not rg.get("secondary-types") and x.get("status", "Official") == "Official" and x.get("date"):
                albs.append((x["date"], x["title"]))
    o = dict(n_mb_matches=len(cands), mb_fetched=True, release_date_musicbrainz=date, mb_date_precision=prec, mb_recording_id=ref["id"])
    if albs:
        fa = [a for a in albs if len(a[0]) == 10] or albs
        o["mb_album_date"], o["mb_album_name"] = sorted(fa)[0]
    return o


def days(a, b):
    try:
        return (pd.Timestamp(a) - pd.Timestamp(b)).days
    except Exception:
        return None


rows = []
for row in U.to_dict("records"):
    it, mb = itunes_pick(row), mb_pick(row)
    r = dict(key=row["key"], canonical_key=CANONICAL.get(row["key"], row["key"]), title=row["title"], primary_artist=row["primary_artist"],
             artist_full=row["artist_full"], in_polymarket=row["in_polymarket"], in_spotify_top10=row["in_spotify_top10"],
             in_hot100_top10=row["in_hot100_top10"], in_sp_top50_debut=row["in_sp_top50_debut"], pm_taker_usd=row["pm_taker_usd"],
             pm_volume_rank=row.get("pm_volume_rank"), sp_first_chart_date=row.get("sp_first_date"), bb_first_chart_date=row.get("bb_first_chart_date"))
    r.update(it)
    r.update(mb)
    di, dm = it.get("release_date_itunes"), mb.get("release_date_musicbrainz")
    notes = []
    spf_any = row.get("sp_first_date") if isinstance(row.get("sp_first_date"), str) else None
    # a release date later than the first Spotify chart day (+1) is impossible: that source matched a re-issue
    if di and spf_any and days(di, spf_any) > 1:
        notes.append(f"itunes date {di} is after first chart day, dropped")
        di = None
    if dm and len(dm) == 10 and spf_any and days(dm, spf_any) > 1:
        notes.append(f"musicbrainz date {dm} is after first chart day, dropped")
        dm = None
    # iTunes YYYY-01-01 is a placeholder: use MusicBrainz when it has anything
    if di and di.endswith("-01-01") and dm:
        notes.append(f"itunes placeholder date {di} ignored")
        di = None
    dm_day = dm if (dm and len(dm) == 10) else None
    spf = row.get("sp_first_date") if isinstance(row.get("sp_first_date"), str) and row.get("sp_first_date") > "2025-10-01" else None

    def chart_ok(d):  # release 0..2 days before the first chart day (iTunes often shows the eve of a Friday release) or 1 day after
        return bool(d and spf and -1 <= days(spf, d) <= 2)

    date, src, conf, why = None, None, "none", "no title+artist match in iTunes or MusicBrainz"
    if di and dm_day and abs(days(di, dm_day)) <= 3:
        # iTunes often shows the eve of the official date (top-30 hand check: when the two sources differ by one day
        # Wikipedia sided with the later date in most cases), so a 1-day gap resolves to the later date
        date = max(di, dm_day) if abs(days(di, dm_day)) == 1 else min(di, dm_day)
        src, conf, why = "itunes+musicbrainz", "high", "two sources agree within 3 days" + ("; 1-day gap, later date taken" if abs(days(di, dm_day)) == 1 else "")
        if chart_ok(di) or chart_ok(dm_day):
            why += "; first Spotify chart day consistent"
    elif chart_ok(di) or chart_ok(dm_day):
        date, src = (di, "itunes") if chart_ok(di) else (dm_day, "musicbrainz")
        other = dm if src == "itunes" else di
        conf = "medium"
        why = "one source, consistent with first Spotify chart day" + (f"; other source says {other}" if other else "; other source missing")
        if src == "itunes" and days(spf, di) == 1:
            date = spf
            why += f"; iTunes shows {di} (eve), shifted to the first chart day"
    elif di and dm:
        if di[:4] == dm[:4] and di < "2025-01-01":
            date, src, conf, why = (dm_day or di), "itunes+musicbrainz", "medium", "catalog song; sources agree on year only"
        elif di < "2025-07-01" and dm < "2025-07-01":
            date, src, conf, why = min(di, dm_day or dm + "-01-01"[len(dm) - 4:] if len(dm) < 10 else dm), "itunes+musicbrainz", "medium", \
                f"catalog song; sources disagree on year (itunes {di}, musicbrainz {dm}); earliest taken"
        else:
            date, src, conf, why = min(di, dm_day or di), "itunes+musicbrainz", "low", f"sources disagree (itunes {di}, musicbrainz {dm}); earliest taken"
    elif di:
        date, src = di, "itunes"
        conf = "medium" if di < "2025-07-01" else "low"
        why = "iTunes only" + ("" if mb.get("mb_fetched") else " (MusicBrainz not queried)") + ("; catalog song" if conf == "medium" else "; not confirmed by chart debut")
    elif dm:
        date, src = (dm if len(dm) == 10 else (dm + "-01-01")[:10] if len(dm) == 4 else dm + "-01"), "musicbrainz"
        conf = "medium" if dm < "2025-07-01" else "low"
        why = "MusicBrainz only" + ("; date precision " + mb.get("mb_date_precision", "") if len(dm) < 10 else "")
    if di and di.endswith("-01-01") and src == "itunes":
        conf, why = "low", why + "; iTunes placeholder date (year only)"
    if notes:
        why += "; " + "; ".join(notes)
    r.update(release_date=date, release_date_source=src, confidence=conf, confidence_reason=why)
    # album: iTunes first (has street dates), MusicBrainz as fallback
    if it.get("it_album_type") in ("album", "ep"):
        r.update(album_name=it["it_album_name"], album_release_date=it["it_album_date"], album_type=it["it_album_type"], album_source="itunes",
                 album_track_count=it["it_album_tracks"])
    elif mb.get("mb_album_name"):
        r.update(album_name=mb["mb_album_name"], album_release_date=mb["mb_album_date"], album_type="album", album_source="musicbrainz")
    elif it.get("it_album_name"):
        r.update(album_name=it["it_album_name"], album_release_date=it["it_album_date"], album_type=it["it_album_type"], album_source="itunes",
                 album_track_count=it["it_album_tracks"])
    rows.append(r)

R = pd.DataFrame(rows)
R["hand_checked"] = False
R["hand_check_note"] = ""
R["hand_check_url"] = ""
R["single_release_date"] = None   # later promotion to single / radio, where the hand check found one
# ---- manual overrides (hand check)
ov_path = CAL / "releases_manual_overrides.csv"
if ov_path.exists():
    OV = pd.read_csv(ov_path, dtype=str).fillna("")
    for o in OV.to_dict("records"):
        m = R.key == o["key"]
        if not m.any():
            print("override key not found:", o["key"])
            continue
        R.loc[m, "hand_checked"] = True
        R.loc[m, "hand_check_note"] = o.get("note", "")
        R.loc[m, "hand_check_url"] = o.get("source_url", "")
        if o.get("release_date"):
            if (R.loc[m, "release_date"] != o["release_date"]).any():
                R.loc[m, "release_date_source"] = "manual:" + (o.get("source") or "wikipedia")
            R.loc[m, "release_date"] = o["release_date"]
            R.loc[m, "confidence"] = o.get("confidence") or "high"
            R.loc[m, "confidence_reason"] = "hand-checked: " + o.get("note", "")
        if o.get("single_release_date"):
            R.loc[m, "single_release_date"] = o["single_release_date"]
        for c in ("album_name", "album_release_date", "album_type"):
            if o.get(c):
                R.loc[m, c] = o[c]
                R.loc[m, "album_source"] = "manual:" + (o.get("source") or "wikipedia")
# duplicate label variants inherit the canonical row
for k, ck in CANONICAL.items():
    if (R.key == k).any() and (R.key == ck).any():
        src_row = R[R.key == ck].iloc[0]
        for c in ["release_date", "release_date_source", "confidence", "confidence_reason", "album_name", "album_release_date", "album_type",
                  "album_source", "album_track_count", "hand_checked", "hand_check_note", "hand_check_url", "single_release_date"]:
            if c in R.columns:
                R.loc[R.key == k, c] = src_row[c]

R["days_release_to_sp_first_chart"] = [days(a, b) if isinstance(a, str) and isinstance(b, str) else np.nan for a, b in zip(R.sp_first_chart_date, R.release_date)]
R["released_with_album"] = (R.release_date == R.album_release_date) & R.album_type.isin(["album", "ep"])
R["is_catalog"] = R.release_date.fillna("9999") < "2025-07-01"
R["release_dow"] = pd.to_datetime(R.release_date, errors="coerce").dt.day_name().str[:3]
R["source"] = np.where(R.release_date_source.notna(), "release_date:" + R.release_date_source.fillna("") + "|album:" + R.get("album_source", pd.Series("", index=R.index)).fillna("none"), "none")
R["built_at"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
cols = ["key", "canonical_key", "title", "primary_artist", "artist_full", "release_date", "release_dow", "release_date_source", "confidence",
        "confidence_reason", "album_name", "album_release_date", "album_type", "album_source", "album_track_count", "released_with_album", "is_catalog",
        "release_date_itunes", "release_date_musicbrainz", "mb_date_precision", "sp_first_chart_date", "bb_first_chart_date",
        "days_release_to_sp_first_chart", "single_release_date", "in_polymarket", "in_spotify_top10", "in_hot100_top10", "in_sp_top50_debut", "pm_taker_usd",
        "pm_volume_rank", "hand_checked", "hand_check_note", "hand_check_url", "n_itunes_matches", "n_mb_matches", "mb_fetched", "itunes_track_name",
        "itunes_artist_name", "itunes_track_id", "itunes_collection_id", "itunes_artist_id", "itunes_url", "mb_recording_id", "source", "built_at"]
for c in cols:
    if c not in R.columns:
        R[c] = np.nan
R = R[cols]
R.to_csv(CAL / "releases.csv", index=False, encoding="utf-8")

core = R[R.in_polymarket | R.in_spotify_top10 | R.in_hot100_top10]
print("rows", len(R), "| core (contender or top-10)", len(core), "| extension (top-50 debuts)", len(R) - len(core))
for nm, x in [("core", core), ("polymarket contenders", R[R.in_polymarket == True]), ("extension", R[~R.index.isin(core.index)])]:
    print(f"\n{nm}: n={len(x)} with release_date={int(x.release_date.notna().sum())} with album_name={int(x.album_name.notna().sum())}")
    print("  confidence:", x.confidence.value_counts().to_dict())
    print("  source:", x.release_date_source.fillna("none").value_counts().to_dict())
    print("  itunes match", int((x.n_itunes_matches > 0).sum()), "| mb fetched", int(x.mb_fetched.fillna(False).sum()), "| mb match", int((x.n_mb_matches > 0).sum()))
pd.set_option("display.width", 300); pd.set_option("display.max_rows", 500); pd.set_option("display.max_colwidth", 38)
import sys
if len(sys.argv) > 1:
    v = R if sys.argv[1] == "all" else R[R.confidence.isin(sys.argv[1].split(","))]
    print(v[["key", "release_date", "confidence", "release_date_itunes", "release_date_musicbrainz", "sp_first_chart_date", "album_name", "album_release_date", "album_type"]].to_string())
