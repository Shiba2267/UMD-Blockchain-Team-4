"""G08 shared helpers: paths, parsers for kworb US daily chart pages and for the US column of kworb track pages."""
import os, re, glob, html
import pandas as pd
from g03_common import RAW, OUT, STRAT, fix_mojibake
from g07_common import akey

DX = os.path.join(STRAT, "data_ext")
REPO = os.path.normpath(os.path.join(STRAT, ".."))
G08 = os.path.join(RAW, "g08")
INT = os.path.join(OUT, "interim")
START = pd.Timestamp("2025-12-01")
TAG = re.compile(r"<[^>]+>")


def _n(s):
    s = (s or "").replace(",", "").replace("+", "").strip()
    if s in ("", "=", "NEW", "RE", "--"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def clean(s):
    return fix_mojibake(html.unescape(TAG.sub("", s or "")).strip())


def parse_us_daily(path):
    """kworb us_daily.html (live or Wayback copy) -> (chart_date or None, DataFrame). Date is read from the page title."""
    raw = open(path, "rb").read().decode("utf-8", "replace")
    m = re.search(r'class="pagetitle">([^<]*)', raw)
    ptitle = m.group(1) if m else ""
    if "United States" not in ptitle or "Daily" not in ptitle:
        return None, pd.DataFrame()
    m = re.search(r"(\d{4})/(\d{2})/(\d{2})", ptitle)
    if not m:
        return None, pd.DataFrame()
    cdate = pd.Timestamp("-".join(m.groups()))
    i = raw.find("<thead>")
    heads = [clean(x) for x in re.findall(r"<th[^>]*>(.*?)</th>", raw[i:raw.find("</thead>", i)], re.S)]
    j = raw.find("<tbody>", i)
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", raw[j:raw.find("</tbody>", j)], re.S):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
        if len(tds) < 8:
            continue
        rec = dict(zip(heads, tds))
        cell = rec.get("Artist and Title", "")
        mt = re.search(r'track/([A-Za-z0-9]{22})\.html"[^>]*>(.*?)</a>', cell, re.S)
        arts = re.findall(r'artist/[A-Za-z0-9]{22}\.html"[^>]*>(.*?)</a>', cell, re.S)
        full = clean(cell)
        title = clean(mt.group(2)) if mt else (full.split(" - ", 1)[1] if " - " in full else full)
        artist = clean(arts[0]) if arts else full.split(" - ", 1)[0]
        rows.append(dict(rank=_n(clean(rec.get("Pos"))), track_id=mt.group(1) if mt else None, title=title, artist=artist,
                         artist_title_raw=full, days_on_chart=_n(clean(rec.get("Days"))),
                         streams=_n(clean(rec.get("Streams"))), streams_chg=_n(clean(rec.get("Streams+"))),
                         roll7=_n(clean(rec.get("7Day"))), roll7_chg=_n(clean(rec.get("7Day+"))),
                         pos_chg_txt=clean(rec.get("P+"))))
    return cdate, pd.DataFrame(rows)


CELLRE = re.compile(r"^\s*(\d+)\s*\(\s*([\d,]+)\s*\)\s*$")


def parse_track_us_daily(path):
    """kworb track page -> (title, artist, [(date, us_rank, us_streams), ...], (first_date, last_date) of the DAILY table).
    Every date between first_date and last_date without a US cell is a day the track was outside the US Top 200."""
    raw = open(path, "rb").read().decode("utf-8", "replace")
    mt = re.search(r"Title:\s*(.*?)<br", raw, re.S); ma = re.search(r"Artist:\s*(.*?)<br", raw, re.S)
    title = clean(mt.group(1)) if mt else None
    artist = clean(ma.group(1)) if ma else None
    i = raw.find('<div class="daily">')
    if i < 0:
        return title, artist, [], None
    tab = raw[i:raw.find("</table>", i)]
    trs = re.findall(r"<tr[^>]*>(.*?)</tr>", tab, re.S)
    if not trs:
        return title, artist, [], None
    heads = [clean(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", trs[0], re.S)]
    k = heads.index("US") if "US" in heads else None
    out, alld = [], []
    for tr in trs[1:]:
        cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)
        if not cells:
            continue
        d = clean(cells[0])
        if not re.match(r"\d{4}/\d{2}/\d{2}$", d):
            continue
        alld.append(d.replace("/", "-"))
        if k is None or len(cells) <= k:
            continue
        m = CELLRE.match(clean(cells[k]))
        if m:
            out.append((d.replace("/", "-"), int(m.group(1)), int(m.group(2).replace(",", ""))))
    return title, artist, out, ((min(alld), max(alld)) if alld else None)


def first_artist(a):
    if not isinstance(a, str):
        return ""
    return re.split(r",|&| feat| ft\.| with ", a)[0].strip()


def nkey(title, artist):
    return akey(title or "") + "|" + akey(first_artist(artist))
