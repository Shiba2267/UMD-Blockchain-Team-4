"""Shared helpers for the spotify_daily audit (04_*). Song key + Polymarket label matching."""
import pandas as pd, numpy as np, re, unicodedata, difflib
R = r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"
KEEPVER = re.compile(r"remix|slowed|sped up|ao vivo|acoustic|instrumental|festival", re.I)


def _ascii(x):
    x = unicodedata.normalize("NFKD", x)
    return "".join(c for c in x if not unicodedata.combining(c)).lower().replace("\ufffd", "").replace("&", "and")


def norm(x):
    """Normalised title. Drops (feat ...), (From "..."), "- 2014 Remaster", "- 1984 Version".
    KEEPS remix/slowed/live/festival tags because those are separate chart entries on Spotify."""
    if not isinstance(x, str):
        return ""
    x = _ascii(x)
    tags = "".join(sorted(set(m.group(0).replace(" ", "") for m in KEEPVER.finditer(x))))
    x = re.sub(r"\(.*?\)|\[.*?\]", "", x)
    x = re.sub(r"\b(feat|ft|featuring)\b\.?.*$", "", x)
    x = re.sub(r" - .*$", "", x)
    x = re.sub(r"\b(remix|remaster(ed)?)\b", "", x)
    b = re.sub(r"[^a-z0-9]", "", x)
    return b + ("~" + tags if tags else "")


def anorm(x):
    return re.sub(r"[^a-z0-9]", "", _ascii(x)) if isinstance(x, str) else ""


def atoks(x):
    if not isinstance(x, str):
        return set()
    parts = re.split(r",| and | ft\.? | feat\.? | x | with ", _ascii(x))
    return {re.sub(r"[^a-z0-9]", "", p) for p in parts if re.sub(r"[^a-z0-9]", "", p)}


def load_spotify():
    s = pd.read_csv(R + r"\YoutubeSpotify-data\spotify_daily.csv", parse_dates=["date"], encoding="utf-8-sig")
    s["tkey"] = s.title.map(norm)
    s["akey"] = s.artist.map(anorm)
    s["song_key"] = s.tkey + "|" + s.akey
    return s


def load_markets(family="spotify_global"):
    m = pd.read_csv(R + r"\polymarket-history\data\markets.csv")
    m = m[m.family == family].copy()

    def tdate(r):
        mm = re.search(r"\((\w+ \d+)\)", r.event_title)
        if not mm:
            return pd.NaT
        y = pd.Timestamp(r.week_end_date)
        d = pd.to_datetime(mm.group(1) + f" {y.year}")
        if (d - y).days > 180:
            d = pd.to_datetime(mm.group(1) + f" {y.year - 1}")
        if (y - d).days > 180:
            d = pd.to_datetime(mm.group(1) + f" {y.year + 1}")
        return d

    m["title_date"] = m.apply(tdate, axis=1)
    return m


def _aok(pm_toks, a, f):
    st = atoks(a) | atoks(f if isinstance(f, str) else "")
    if st & pm_toks:
        return True
    for x in st:
        for y in pm_toks:
            if (len(x) > 3 and len(y) > 3 and (x in y or y in x)) or difflib.SequenceMatcher(None, x, y).ratio() >= 0.85:
                return True
    return False


def match_markets(m, s):
    cat = s.groupby("song_key").agg(tkey=("tkey", "first"), artist=("artist", "first"), title=("title", "first"),
                                    feat=("featured", "first"), n=("date", "size")).reset_index()
    groups = cat.groupby("tkey").groups
    tkeys = list(groups)
    keys = []
    types = []
    for r in m.itertuples():
        cands = [(r.song, r.artist, "exact")]
        if isinstance(r.artist, str):
            cands.append((r.artist, r.song, "swapped"))  # "Artist - Song" labels
        hit = None
        for song, artist, typ in cands:
            tk = norm(song)
            at = atoks(artist)
            if not tk:
                continue
            if tk in groups:
                pool = [(tk, typ)]
            else:
                close = difflib.get_close_matches(tk, tkeys, n=3, cutoff=0.88)
                pool = [(k, typ + "_fuzzy_title") for k in close]
            for k, t in pool:
                c = cat.loc[groups[k]]
                if at:
                    c = c[[_aok(at, a, f) for a, f in zip(c.artist, c.feat)]]
                    if len(c) == 0:
                        continue
                elif len(c) > 1:
                    t += "_ambiguous_no_artist"
                hit = (c.sort_values("n", ascending=False).song_key.iloc[0], t)
                break
            if hit:
                break
        keys.append(hit[0] if hit else np.nan)
        types.append(hit[1] if hit else "unmatched")
    m = m.copy()
    m["song_key"] = keys
    m["match_type"] = types
    return m
