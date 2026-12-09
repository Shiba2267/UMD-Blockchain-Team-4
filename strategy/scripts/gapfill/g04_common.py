"""G04 shared helpers: paths, fast regex parsers for kworb daily chart pages and track pages, song keys."""
import os, re, sys, glob, gzip, json, html, unicodedata
import pandas as pd, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
STRAT = os.path.normpath(os.path.join(HERE, "..", ".."))
REPO = os.path.normpath(os.path.join(STRAT, ".."))
DX = os.path.join(STRAT, "data_ext")
OUT = os.path.join(DX, "spotify")
RAW = os.path.join(OUT, "raw")
INT = os.path.join(OUT, "interim"); os.makedirs(INT, exist_ok=True)
TAB = os.path.join(OUT, "g04_tables"); os.makedirs(TAB, exist_ok=True)
TAG = re.compile(r"<[^>]+>")
START = "2025-09-19"          # before the team file starts, so D-7 / weekly solves have context
HOLDOUT_AFTER = "2026-11-13"
# G04_VARIANT=noofficial builds a second panel WITHOUT the official Spotify files (validation only; see g04_e_validate.py)
VARIANT = os.environ.get("G04_VARIANT", "")
if VARIANT:
    INT_V = os.path.join(INT, "g04_variant_" + VARIANT); OUT_V = INT_V; TAB_V = os.path.join(INT_V, "tables")
    os.makedirs(TAB_V, exist_ok=True)
else:
    INT_V, OUT_V, TAB_V = INT, OUT, TAB


def fix_mojibake(s):
    if s and ("Ã" in s or "â€" in s or "Â" in s):
        try:
            return s.encode("cp1252").decode("utf-8")
        except Exception:
            return s
    return s


def _n(s):
    s = s.replace(",", "").replace("+", "").strip()
    if s in ("", "=", "NEW", "RE", "--"):
        return None
    try:
        return int(s)
    except ValueError:
        return None


def parse_daily_chart(path):
    """kworb global_daily.html (live or Wayback) -> (chart_date 'YYYY-MM-DD' or None, DataFrame)"""
    raw = open(path, "rb").read().decode("utf-8", "replace")
    m = re.search(r'class="pagetitle">([^<|]*)', raw)
    ptitle = m.group(1) if m else ""
    if "Global" not in ptitle or "Daily" not in ptitle:
        return None, pd.DataFrame()
    m = re.search(r"(\d{4})/(\d{2})/(\d{2})", ptitle)
    if not m:
        return None, pd.DataFrame()
    cdate = "-".join(m.groups())
    th = re.search(r"<thead>(.*?)</thead>", raw, re.S)
    heads = [TAG.sub("", x).strip() for x in re.findall(r"<th[^>]*>(.*?)</th>", th.group(1), re.S)] if th else []
    body = raw[raw.find("<tbody>"):]
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.S):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
        if len(tds) < 8:
            continue
        rec = dict(zip(heads, tds))
        mt = re.search(r'track/([A-Za-z0-9]{22})\.html">(.*?)</a>', rec.get("Artist and Title", ""), re.S)
        ma = re.search(r'artist/([A-Za-z0-9]{22})\.html">(.*?)</a>', rec.get("Artist and Title", ""), re.S)
        g = lambda k: _n(TAG.sub("", rec.get(k, "")))
        rows.append(dict(rank=g("Pos"), track_id=mt.group(1) if mt else None,
                         title=fix_mojibake(html.unescape(TAG.sub("", mt.group(2)))) if mt else None,
                         artist=fix_mojibake(html.unescape(TAG.sub("", ma.group(2)))) if ma else None,
                         artist_title_raw=fix_mojibake(html.unescape(TAG.sub("", rec.get("Artist and Title", "")))).strip(),
                         days=g("Days"), peak=g("Pk"), streams=g("Streams"), streams_chg=g("Streams+"),
                         d7=g("7Day"), d7_chg=g("7Day+"), total=g("Total"),
                         p_chg_txt=TAG.sub("", rec.get("P+", "")).strip()))
    return cdate, pd.DataFrame(rows)


CELL = re.compile(r"^\s*(\d+)\s*(?:\(\s*([\d,]+)\s*\))?\s*$")


def parse_track_page(path):
    """kworb track page -> (page_title, daily DataFrame[date, rank, streams], weekly DataFrame[date, rank, streams]);
    Global column only."""
    raw = open(path, "rb").read().decode("utf-8", "replace")
    m = re.search(r"<title>(.*?)</title>", raw, re.S)
    ptitle = fix_mojibake(html.unescape(m.group(1))).replace(" - Spotify Chart History", "").strip() if m else ""
    out = {}
    for key in ("daily", "weekly"):
        i = raw.find('<div class="%s">' % key)
        rows = []
        if i >= 0:
            j = raw.find("</table>", i)
            blk = raw[i:j]
            heads = [TAG.sub("", x).strip() for x in re.findall(r"<th[^>]*>(.*?)</th>", blk, re.S)]
            if "Global" in heads:
                gi = heads.index("Global")
                for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", blk, re.S):
                    tds = [TAG.sub("", x).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
                    if len(tds) <= gi or not re.match(r"\d{4}/\d{2}/\d{2}$", tds[0]):
                        continue
                    mm = CELL.match(tds[gi])
                    if mm:
                        rows.append((tds[0].replace("/", "-"), int(mm.group(1)),
                                     int(mm.group(2).replace(",", "")) if mm.group(2) else None))
        out[key] = pd.DataFrame(rows, columns=["date", "rank", "streams"])
    return ptitle, out["daily"], out["weekly"]


def parse_track_page_dash(path):
    """dates listed in a kworb track page's daily table whose Global cell is '--': the track charted in some country that
    day but was NOT on the Global daily Top 200 -> list of 'YYYY-MM-DD'. The newest date of the table is skipped:
    kworb loads countries one by one, so on the newest day a '--' can simply mean "Global not loaded yet"."""
    raw = open(path, "rb").read().decode("utf-8", "replace")
    i = raw.find('<div class="daily">')
    out, last = [], ""
    if i >= 0:
        blk = raw[i:raw.find("</table>", i)]
        heads = [TAG.sub("", x).strip() for x in re.findall(r"<th[^>]*>(.*?)</th>", blk, re.S)]
        if "Global" in heads:
            gi = heads.index("Global")
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", blk, re.S):
                tds = [TAG.sub("", x).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
                if len(tds) > gi and re.match(r"\d{4}/\d{2}/\d{2}$", tds[0]):
                    last = max(last, tds[0].replace("/", "-"))
                    if tds[gi] == "--":
                        out.append(tds[0].replace("/", "-"))
    return [d for d in out if d < last]


def parse_track_page_listed(path):
    """all dates that have a row in a kworb track page's daily table (any country). kworb prints one row per day on which
    the track was on at least one country chart (Global is one of the columns) and keeps the newest 31 such rows, so a day
    without a row between two listed days is a day the track id was on NO chart, i.e. outside the Global daily Top 200."""
    raw = open(path, "rb").read().decode("utf-8", "replace")
    i = raw.find('<div class="daily">')
    if i < 0:
        return []
    blk = raw[i:raw.find("</table>", i)]
    return sorted(set(d.replace("/", "-") for d in re.findall(r"<td[^>]*>\s*(\d{4}/\d{2}/\d{2})\s*</td>", blk)))


def _asc(x):
    x = unicodedata.normalize("NFKD", str(x))
    return "".join(c for c in x if not unicodedata.combining(c)).lower().replace("�", "").replace("’", "'")


VERSION_WORDS = ("remix", "slowed", "sped up", "acoustic", "live", "instrumental", "a cappella", "demo", "naughty version",
                 "original version", "rerecorded", "re-recorded", "edit", "stripped", "extended", "solo version")


def ntitle(x):
    """normalised title; a version tag keeps remixes / alternate versions as separate songs"""
    x = _asc(x)
    tag = ""
    for w in VERSION_WORDS:
        if re.search(r"(\(|\[| - )[^()\[\]]*\b" + re.escape(w) + r"\b", x):
            tag = "~" + re.sub(r"[^a-z0-9]", "", w)
            break
    x = re.sub(r"\(.*?\)|\[.*?\]", " ", x)
    x = re.sub(r"\b(feat|ft|featuring)\b\.?.*$", " ", x)
    x = re.sub(r" - .*$", " ", x)
    x = re.sub(r"[^a-z0-9]", "", x)
    return x + tag


def nartist(x):
    x = _asc(x)
    x = re.split(r",|&| and | ft\.? | feat\.? | x | with |:|;", x)[0]
    return re.sub(r"[^a-z0-9]", "", x)


def week_thu(d):
    """Thursday ending the Fri..Thu chart week that contains date d"""
    d = pd.Timestamp(d).normalize()
    return d + pd.Timedelta(days=(3 - d.weekday()) % 7)
