"""G07 step c: build the song crosswalk.

Inputs : data_ext/pm/market_master.csv (fallback polymarket-history/data/markets.csv), catalogs from g07_a_catalogs.py,
         optional work/kworb_artist_song_hits.csv (g07_b), calendar/releases.csv, hand decisions in g07_hand.py
Outputs: data_ext/xwalk/song_crosswalk.csv   one row per song
         data_ext/xwalk/market_to_song.csv   one row per named market
         data_ext/xwalk/song_track_ids.csv   one row per (song, Spotify track id) with role and evidence
         data_ext/xwalk/work/review_dump.txt every automatic and hand decision, for reading
No network access.
"""
import re, sys, datetime as dt
import pandas as pd, numpy as np
from g07_common import REPO, DX, XW, WORK, asc, tbase, akey, atoks
import g07_hand as H

TODAY = "2026-12-01"
VERSION_RE = re.compile(r"remix|rem/x|\bversion\b|\bedit\b|\blive\b|acoustic|instrumental|sped up|slowed|re-?record|\bduet\b|karaoke|remaster|\bdub\b|\bmix\b", re.I)

# ------------------------------------------------------------------ markets
mm_path = DX / "pm" / "market_master.csv"
if mm_path.exists():
    m = pd.read_csv(mm_path)
    m_src = "data_ext/pm/market_master.csv"
else:
    m = pd.read_csv(REPO / "polymarket-history" / "data" / "markets.csv")
    m = m[m.song.notna() & (m.label != "Other")].copy()
    m_src = "polymarket-history/data/markets.csv"
m = m[m.label.astype(str).str.strip().str.lower() != "other"].copy()
print("markets:", len(m), "from", m_src, "| distinct labels:", m.label.nunique())


def first_artist(a):
    return akey(re.split(r",|&| ft\.? | feat\.? | [Ff]eaturing | [Ww]ith |:", str(a))[0])


def norm_full(t):
    """strict title key: keeps version words; drops only (feat ...)/(from ...)/(with ...) brackets and punctuation"""
    x = asc(t)
    x = re.sub(r"[\(\[]\s*(feat|ft|featuring|from|with|w/)\b.*?[\)\]]", " ", x)
    return re.sub(r"[^a-z0-9]", "", x)


m["auto_key"] = m.song.map(tbase) + "|" + m.artist.map(first_artist)
m["song_key"] = m.auto_key.map(lambda k: H.KEY_MERGE.get(k, k))
m["won_b"] = m.won.astype(str).str.lower().eq("true")

# ------------------------------------------------------------------ catalogs
sp = pd.read_csv(WORK / "spotify_track_catalog.csv", encoding="utf-8-sig")
for c in ("featured", "first_date_seen", "last_date_seen", "title", "artist", "title_variants", "sources"):
    sp[c] = sp[c].fillna("").astype(str)
hits_p = WORK / "kworb_artist_song_hits.csv"
if hits_p.exists():
    h = pd.read_csv(hits_p, encoding="utf-8-sig")
    for r in h.itertuples():
        if r.track_id not in set(sp.track_id):
            sp = pd.concat([sp, pd.DataFrame([dict(track_id=r.track_id, title=r.title, artist=r.artist, featured="", title_variants=r.title,
                                                   n_sources=1, sources="html:xwalk/raw(kworb artist page)", n_rows=1, first_date_seen="",
                                                   last_date_seen="", max_streams_seen=np.nan, best_rank_seen=np.nan,
                                                   in_team_daily_csv=False, tbase=tbase(r.title), akey=akey(r.artist))])], ignore_index=True)
        else:
            sp.loc[sp.track_id == r.track_id, "sources"] += " | html:xwalk/raw(kworb artist page)"
bb = pd.read_csv(WORK / "billboard_catalog.csv", encoding="utf-8-sig")
rd = pd.read_csv(WORK / "radio_catalog.csv", encoding="utf-8-sig")
ap = pd.read_csv(WORK / "apple_catalog.csv", encoding="utf-8-sig", dtype=str).fillna("")
ap["n_rows"] = pd.to_numeric(ap.n_rows, errors="coerce").fillna(0)
for d in (sp, bb, rd, ap):
    d["tbase"] = d.title.map(tbase)

# per-track daily coverage in the team file (Global) and in the G02 recent file
td = pd.read_csv(REPO / "YoutubeSpotify-data" / "spotify_daily.csv", encoding="utf-8-sig", usecols=["date", "track_id", "streams", "us_streams"])
tdg = td.groupby("track_id").agg(team_daily_days=("date", "nunique"), team_daily_first=("date", "min"), team_daily_last=("date", "max"),
                                 team_us_days=("us_streams", "count"))
rec_p = DX / "spotify" / "daily_recent_global_us.parquet"
if rec_p.exists():
    rc = pd.read_parquet(rec_p)
    rcg = rc.groupby("track_id").agg(g02_recent_rows=("stream_date", "size"), g02_first=("stream_date", "min"), g02_last=("stream_date", "max"))
else:
    rcg = pd.DataFrame(columns=["g02_recent_rows", "g02_first", "g02_last"])

rel_p = DX / "calendar" / "releases.csv"
rel = pd.read_csv(rel_p) if rel_p.exists() else None
hol_p = DX / "holiday" / "holiday_track_ids.csv"
hol = pd.read_csv(hol_p) if hol_p.exists() else None


def artist_ok(cand_tokens, song_tokens):
    if cand_tokens & song_tokens:
        return True
    return any((len(x) > 3 and len(y) > 3 and (x in y or y in x)) for x in cand_tokens for y in song_tokens)


dump = []
songs, tracks = [], []
for key, g in m.groupby("song_key"):
    lab = g.groupby("label").size().sort_values(ascending=False)
    pm_titles = g.groupby("song").size().sort_values(ascending=False)
    pm_artists = g.groupby("artist").size().sort_values(ascending=False)
    # the "Artist - Song" label has song/artist swapped in the parse
    swapped = [l for l in lab.index if l.startswith("Drake & Don Toliver - ")]
    title_strs = [t for t in pm_titles.index if not any(l.startswith(t + " - ") for l in swapped)] or list(pm_titles.index)
    artist_strs = [a for a in pm_artists.index if a not in ("Solar Eclipse",)]
    tbs = {tbase(t) for t in title_strs} | set(H.EXTRA_TBASE.get(key, []))
    tbs.discard("")
    toks = set().union(*[atoks(a) for a in artist_strs]) | set(H.ARTIST_ALIAS.get(key, []))
    toks |= {key.split("|")[1]}
    label_norms = {norm_full(t) for t in title_strs}
    # labels like "Dracula - JENNIE Remix - Tame Impala & JENNIE": full label minus artist tail also counts
    for l in lab.index:
        label_norms.add(norm_full(re.sub(r"\s+(-|by)\s+[^-]*$", "", l)))
    dump.append(f"\n=== {key} | markets={len(g)} | labels: " + " || ".join(f"{l} [{n}]" for l, n in lab.items()))

    # ---------------- Spotify
    cand = sp[sp.tbase.isin(tbs)].copy()
    cand["aok"] = np.array([artist_ok(atoks(a) | atoks(f), toks) for a, f in zip(cand.artist, cand.featured)], dtype=bool)
    others = cand[~cand.aok]
    cand = cand[cand.aok]
    rows = []
    for r in cand.itertuples():
        hand = H.TRACK_ROLE.get(r.track_id)
        if hand and hand[0] == key:
            role, basis, note = hand[1], "hand", hand[2]
        else:
            variants = [v for v in r.title_variants.split(" || ") if v]
            exact = any(norm_full(v) in label_norms for v in variants)
            role = "named_version" if exact else "other_version"
            basis = "auto: exact title + artist" if exact else "auto: same base title + artist, different version text"
            note = ""
        rows.append(dict(song_key=key, track_id=r.track_id, role=role, spotify_title=r.title, spotify_artist=r.artist,
                         spotify_featured=r.featured, first_date_seen=r.first_date_seen, last_date_seen=r.last_date_seen,
                         has_dated_rows=bool(r.first_date_seen), n_sources=r.n_sources, in_team_daily_csv=bool(r.in_team_daily_csv),
                         max_streams_seen=r.max_streams_seen, best_rank_seen=r.best_rank_seen, decision_basis=basis, note=note,
                         sources=r.sources))
    for tid, (k2, role, note) in H.TRACK_ROLE.items():   # hand rows whose title would not be proposed automatically
        if k2 == key and tid not in {x["track_id"] for x in rows}:
            c = sp[sp.track_id == tid]
            if len(c):
                r = c.iloc[0]
                rows.append(dict(song_key=key, track_id=tid, role=role, spotify_title=r.title, spotify_artist=r.artist,
                                 spotify_featured=r.featured, first_date_seen=r.first_date_seen, last_date_seen=r.last_date_seen,
                                 has_dated_rows=bool(r.first_date_seen), n_sources=r.n_sources, in_team_daily_csv=bool(r.in_team_daily_csv),
                                 max_streams_seen=r.max_streams_seen, best_rank_seen=r.best_rank_seen, decision_basis="hand", note=note,
                                 sources=r.sources))
    rows.sort(key=lambda x: (x["role"] != "named_version", -(1 if x["has_dated_rows"] else 0), x["last_date_seen"] or "", ), reverse=False)
    named = sorted([x for x in rows if x["role"] == "named_version"], key=lambda x: (x["has_dated_rows"], x["last_date_seen"]), reverse=True)
    other = sorted([x for x in rows if x["role"] == "other_version"], key=lambda x: (x["has_dated_rows"], x["last_date_seen"]), reverse=True)
    for x in named + other:
        dump.append(f"  SP {x['role']:13s} {x['track_id']} | {x['spotify_title']} | {x['spotify_artist']} | w/ {x['spotify_featured']} | "
                    f"{x['first_date_seen']}..{x['last_date_seen']} nsrc={x['n_sources']} team={x['in_team_daily_csv']} | {x['decision_basis']} {x['note']}")
    oth_sp = others[(others.n_rows >= 5) | (others.last_date_seen >= "2025-10-01")]
    if len(others):
        dump.append("  SP not-this-song (same title, other artist): " + "; ".join(
            f"{r.artist} - {r.title} [{r.track_id[:6]} {r.last_date_seen}]" for r in others.sort_values("n_rows", ascending=False).head(10).itertuples()))
    tracks += named + other

    # ---------------- Billboard
    bc = bb[bb.tbase.isin(tbs)].copy()
    bc["aok"] = np.array([artist_ok(atoks(a), toks) for a in bc.artist], dtype=bool)
    b_ok = bc[bc.aok].sort_values("last_chart_date", ascending=False)
    b_no = bc[~bc.aok & (bc.last_chart_date >= "2025-10-01")]
    for r in b_ok.itertuples():
        dump.append(f"  BB ok   {r.title} | {r.artist} | {r.first_chart_date[:10]}..{r.last_chart_date[:10]} wks={r.weeks} peak={r.peak}")
    for r in b_no.itertuples():
        dump.append(f"  BB not-this-song {r.title} | {r.artist} | {r.first_chart_date[:10]}..{r.last_chart_date[:10]} wks={r.weeks}")

    # ---------------- kworb radio
    rcand = rd[rd.tbase.isin(tbs)].copy()
    rcand["aok"] = np.array([artist_ok(atoks(a), toks) for a in rcand.artist], dtype=bool)
    rcand["ver"] = np.array([bool(VERSION_RE.search(t)) and key not in H.ALLOW_VERSION_TITLES and norm_full(t) not in label_norms for t in rcand.title], dtype=bool)
    r_ok = rcand[rcand.aok & ~rcand.ver & ~rcand.artist_title_raw.isin(H.RADIO_DROP)].sort_values("days", ascending=False)
    for r in r_ok.itertuples():
        dump.append(f"  RD ok   {r.artist_title_raw} | {str(r.first_date)[:10]}..{str(r.last_date)[:10]} days={r.days}")
    for r in rcand[rcand.aok & rcand.ver].itertuples():
        dump.append(f"  RD other-version (dropped) {r.artist_title_raw} | days={r.days}")

    # ---------------- Apple
    acand = ap[ap.tbase.isin(tbs)].copy()
    acand["aok"] = np.array([artist_ok(atoks(a), toks) if a else False for a in acand.artist], dtype=bool)
    acand["ver"] = np.array([bool(VERSION_RE.search(t)) and key not in H.ALLOW_VERSION_TITLES and norm_full(t) not in label_norms for t in acand.title], dtype=bool)
    keep = (acand.aok & ~acand.ver & ~acand.apple_id.isin(H.APPLE_DROP)) | acand.apple_id.map(lambda i: H.APPLE_KEEP.get(i) == key).astype(bool)
    a_ok = acand[keep].copy()
    a_ok["chart_seen"] = a_ok.sources.str.contains("wayback|live:")
    a_ok = a_ok.sort_values(["chart_seen", "n_rows"], ascending=False)
    for r in a_ok.itertuples():
        dump.append(f"  AP ok   {r.apple_id} | {r.title} | {r.artist} | {r.sources}")
    for r in acand[~keep].itertuples():
        dump.append(f"  AP dropped {r.apple_id} | {r.title} | {r.artist} | aok={r.aok} ver={r.ver}")

    # ---------------- release date (G14)
    rel_date = rel_conf = rel_src = g14 = ""
    is_cat = ""
    if rel is not None:
        rk = rel.key.str.split("|", expand=True)
        cand_r = rel[(rk[0].str.replace(r"~.*$", "", regex=True).isin(tbs)) & np.array([artist_ok({str(a)}, toks) for a in rk[1]])].copy()
        cand_r2 = rel[rel.canonical_key.isin(cand_r.canonical_key) | rel.key.isin(cand_r.canonical_key)]
        cand_r = pd.concat([cand_r, cand_r2]).drop_duplicates("key")
        if len(cand_r):
            g14 = "|".join(cand_r.key.str.replace("|", "/", regex=False))
            c2 = cand_r[cand_r.release_date.notna()].copy()
            if len(c2):
                c2["o"] = c2.confidence.map({"high": 0, "medium": 1, "low": 2}).fillna(3)
                c2 = c2.sort_values(["release_date", "o"])        # earliest dated release = first release of the song
                rr = c2.iloc[0]
                rel_date, rel_conf, rel_src = rr.release_date, rr.confidence, f"calendar/releases.csv[{rr.key}]:{rr.release_date_source}"
                is_cat = rr.is_catalog
            if key in H.REL_DROP:
                rel_date = rel_conf = is_cat = ""
                rel_src = "dropped in review: " + H.REL_DROP[key]
            for r in cand_r.itertuples():
                dump.append(f"  REL {r.key} | {r.release_date} | {r.confidence} | itunes='{r.itunes_track_name}' catalog={r.is_catalog}")

    # ---------------- canonical names
    canon = H.CANON.get(key, {})
    c_title = canon.get("title") or (re.sub(r"\s*[\(\[]\s*(from|feat)\b.*$", "", named[0]["spotify_title"], flags=re.I).strip() if named else pm_titles.index[0])
    c_artist = canon.get("artist") or (named[0]["spotify_artist"] if named else re.split(r",| & | ft\.? | feat\.? ", pm_artists.index[0])[0].strip())
    feat = ", ".join({p.strip().lower(): p.strip() for x in named[::-1] for p in x["spotify_featured"].split(",")
                      if p.strip() and p.strip() != "Grand Theft Auto VI"}.values())

    # ---------------- flags + policy
    codes, caution = [], False
    n_named_dated = sum(x["has_dated_rows"] for x in named)
    if not named:
        codes.append("no_spotify_id"); flag = "unresolved"
    if named and n_named_dated == 0:
        codes.append("spotify_id_without_dated_rows"); caution = True
    if len(named) > 1:
        codes.append("reissue_track_ids")
    if any(x["has_dated_rows"] for x in other):
        codes.append("multi_version_separate_spotify_rows"); caution = True
    elif other:
        codes.append("other_version_ids_undated")
    act_sp = others[others.last_date_seen >= "2025-10-01"]
    same_title = sorted(set(act_sp.artist) | set(b_no.artist))
    if same_title:
        codes.append("same_title_other_artist_on_charts"); caution = caution or len(b_no) > 0 or (act_sp.n_rows >= 20).any()
    if len(b_ok) == 0:
        codes.append("no_hot100_row")
    if len(b_ok.artist.unique()) > 1:
        codes.append("billboard_credit_changed")
    if len(r_ok) == 0:
        codes.append("no_kworb_radio_row")
    if len(a_ok) == 0:
        codes.append("no_apple_id")
    if len(lab) > 1:
        codes.append("label_variants")
    if key in H.CANON and key in ("lacancion|jbalvin", "flowerinahurricane|justice", "father|kanyewest"):
        codes.append("artist_credit_differs_across_sources"); caution = True
    if key in H.SEASONAL:
        codes.append("seasonal_reentry:" + H.SEASONAL[key])
    if key in ("thechristmassongmerrychristmastoyou|natkingcole",):
        codes.append("id_and_title_switch_between_seasons"); caution = True
    if key in ("stateside|pinkpantheress", "wonderwall|oasis"):
        codes.append("label_title_differs_by_family"); caution = True
    flag = "unresolved" if not named else ("caution" if caution else "ok")
    if key in H.REVIEW:
        flag = H.REVIEW[key][0]; codes.append(H.REVIEW[key][1])

    pol = []
    if len(named) == 1 and not other:
        pol.append("Single Spotify track id; one version.")
    if len(named) > 1:
        pol.append(f"{len(named)} Spotify track ids for the SAME recording (re-issue / id switch: "
                   + "; ".join(f"{x['track_id']} {x['first_date_seen'] or 'undated'}..{x['last_date_seen'] or ''}" for x in named[::-1])
                   + "). They are one chart row at any time: take the MAX per date, never the sum (around a switch the mirror repeats the same value under both ids).")
    if other:
        pol.append("Other versions that are SEPARATE Spotify chart rows (not counted in a Spotify market): "
                   + "; ".join(f"{x['spotify_title']} [{x['track_id']}]" for x in other) + ". Billboard merges versions of a song into one Hot 100 entry.")
    if same_title:
        pol.append("Same title by other artists on charts since 2025-10 (different songs, never merge): " + ", ".join(same_title[:8]) + ".")
    if key in H.SEASONAL:
        pol.append({"christmas": "Christmas catalogue song: re-enters every November-January under the same track id; expect zero rows the rest of the year.",
                    "christmas_new_release_2026": "New 2026 Christmas release (seasonal curve, no prior-season history).",
                    "halloween": "Halloween re-entry: charts in the last week of October / first days of November only."}[H.SEASONAL[key]])
    if key in H.POLICY:
        pol.append(H.POLICY[key])

    fam = lambda f: int((g.family == f).sum())
    main_bb = b_ok.iloc[0] if len(b_ok) else None
    songs.append(dict(
        song_key=key, canonical_title=c_title, primary_artist=c_artist, featured_artists=feat,
        pm_labels="|".join(lab.index.str.strip()), n_pm_label_variants=len(lab), n_markets=len(g), n_events=g.event_id.nunique(),
        n_markets_spotify_global=fam("spotify_global"), n_markets_spotify_us=fam("spotify_us"), n_markets_billboard=fam("billboard_hot100"),
        first_title_date=g.title_date.min(), last_title_date=g.title_date.max(), n_wins=int(g.won_b.sum()),
        n_holdout_markets=int(g.is_holdout.sum()) if "is_holdout" in g else np.nan,
        pm_taker_usd=round(float(g.taker_usd.sum()), 2) if "taker_usd" in g else np.nan,
        spotify_track_ids="|".join(x["track_id"] for x in named), n_spotify_track_ids=len(named),
        spotify_current_track_id=named[0]["track_id"] if named else "",
        spotify_title=named[0]["spotify_title"] if named else "",
        spotify_other_version_track_ids="|".join(x["track_id"] for x in other),
        spotify_other_version_titles="|".join(dict.fromkeys(x["spotify_title"] for x in other)),
        spotify_first_date_seen=min([x["first_date_seen"] for x in named if x["first_date_seen"]] or [""]),
        spotify_last_date_seen=max([x["last_date_seen"] for x in named if x["last_date_seen"]] or [""]),
        billboard_title=main_bb.title if main_bb is not None else "", billboard_artist=main_bb.artist if main_bb is not None else "",
        billboard_variants=" || ".join(f"{r.title} ~ {r.artist}" for r in b_ok.itertuples()),
        billboard_first_chart_date=b_ok.first_chart_date.min()[:10] if len(b_ok) else "",
        billboard_last_chart_date=b_ok.last_chart_date.max()[:10] if len(b_ok) else "",
        billboard_peak=int(b_ok.peak.min()) if len(b_ok) else np.nan,
        kworb_radio_name=r_ok.artist_title_raw.iloc[0] if len(r_ok) else "",
        kworb_radio_name_variants=" || ".join(r_ok.artist_title_raw),
        apple_id=a_ok.apple_id.iloc[0] if len(a_ok) else "", apple_ids="|".join(a_ok.apple_id),
        apple_id_basis=("seen on an Apple/iTunes chart source" if a_ok.chart_seen.iloc[0] else "iTunes search only (calendar/releases.csv), not seen on a chart") if len(a_ok) else "",
        release_date=rel_date, release_date_confidence=rel_conf, release_date_source=rel_src, release_date_note=H.REL_SUSPECT.get(key, H.REL_DROP.get(key, "")), is_catalog=is_cat, g14_release_keys=g14,
        seasonal=H.SEASONAL.get(key, ""), same_title_other_artists="; ".join(same_title),
        version_policy=" ".join(pol), review_flag=flag, review_codes=";".join(dict.fromkeys(codes)),
        hand_reviewed=True, reviewed_on=TODAY, source=f"{m_src} + on-disk catalogs (see README)",
    ))

sw = pd.DataFrame(songs).sort_values("n_markets", ascending=False)
tk = pd.DataFrame(tracks)
tk = tk.merge(tdg, left_on="track_id", right_index=True, how="left").merge(rcg, left_on="track_id", right_index=True, how="left")
tk["team_daily_days"] = tk.team_daily_days.fillna(0).astype(int)
tk["source"] = "on-disk kworb mirrors (see sources column)"
tk["quality"] = np.where(tk.decision_basis.eq("hand"), "hand_decision", np.where(tk.role.eq("named_version"), "auto_exact_reviewed", "auto_version_reviewed"))
tk.loc[~tk.has_dated_rows, "quality"] += "|undated_listing_only"   # id seen only on a track/artist page: no chart row on disk to confirm it
dup = tk[tk.duplicated("track_id", keep=False)]
assert dup.empty, dup[["song_key", "track_id"]]

mk_cols = [c for c in ("market_id", "event_id", "family", "rank", "event_title", "title_date", "tracking_week_fri", "tracking_week_thu",
                       "is_holdout", "has_price_history", "label", "song", "artist", "song_key") if c in m.columns]
mk = m[mk_cols].rename(columns={"song": "pm_song_parsed", "artist": "pm_artist_parsed"}).merge(
    sw[["song_key", "canonical_title", "primary_artist", "spotify_track_ids", "billboard_title", "billboard_artist", "review_flag"]], on="song_key", how="left")
mk["resolves_on"] = np.where(mk.family.eq("billboard_hot100"), "Hot 100 entry (all versions merged): billboard_title/billboard_artist",
                             "Spotify chart row of spotify_track_ids (max per date over ids; other versions excluded)")
mk["match_method"] = "label -> song_key by normalised title+first artist, clusters hand-reviewed (g07_hand.KEY_MERGE)"
mk["source"] = m_src
mk["quality"] = mk.review_flag.map({"ok": "ok", "caution": "ok_see_version_policy", "unresolved": "song_identified_no_spotify_id"})
assert mk.song_key.notna().all() and mk.canonical_title.notna().all()
assert mk.market_id.is_unique

sw.to_csv(XW / "song_crosswalk.csv", index=False, encoding="utf-8-sig")
tk.to_csv(XW / "song_track_ids.csv", index=False, encoding="utf-8-sig")
mk.to_csv(XW / "market_to_song.csv", index=False, encoding="utf-8-sig")
(WORK / "review_dump.txt").write_text("\n".join(dump), encoding="utf-8")

# ------------------------------------------------------------------ report
print(f"song_crosswalk.csv: {len(sw)} songs | market_to_song.csv: {len(mk)} markets ({mk.song_key.notna().mean():.1%} mapped) | song_track_ids.csv: {len(tk)} rows")
print("review_flag:", sw.review_flag.value_counts().to_dict())
print("songs with >=1 named Spotify id:", int((sw.n_spotify_track_ids > 0).sum()), "| with >1:", int((sw.n_spotify_track_ids > 1).sum()),
      "| with other-version ids:", int((sw.spotify_other_version_track_ids != "").sum()))
print("songs with Hot 100 string:", int((sw.billboard_title != "").sum()), "| radio name:", int((sw.kworb_radio_name != "").sum()),
      "| apple id:", int((sw.apple_id != "").sum()), "| release date:", int((sw.release_date.astype(str) != "").sum()))
print("track roles:", tk.role.value_counts().to_dict(), "| basis:", tk.decision_basis.str[:4].value_counts().to_dict())
print("markets by quality:", mk.quality.value_counts().to_dict())
codes = pd.Series([c.split(":")[0] for x in sw.review_codes for c in x.split(";") if c]).value_counts()
print("review codes:\n" + codes.to_string())
if "is_holdout" in mk:
    print("holdout markets mapped:", int(mk.is_holdout.sum()))
