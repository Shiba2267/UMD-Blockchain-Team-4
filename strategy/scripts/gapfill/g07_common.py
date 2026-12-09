"""G07 shared helpers: paths and normalisation used by the song crosswalk scripts. No network access anywhere in G07."""
import re, unicodedata, pathlib, sys

REPO = pathlib.Path(r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4")
ST = REPO / "strategy"
DX = ST / "data_ext"
XW = DX / "xwalk"
WORK = XW / "work"
HAND = XW / "hand"
for d in (XW, WORK, HAND):
    d.mkdir(parents=True, exist_ok=True)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def asc(x):
    """lower-case ASCII fold; curly quotes -> straight; replacement char dropped"""
    x = unicodedata.normalize("NFKD", str(x))
    x = "".join(c for c in x if not unicodedata.combining(c)).lower()
    return x.replace("\ufffd", "").replace("\u2019", "'").replace("\u2018", "'").replace("&amp;", "&")


def tbase(x):
    """LOOSE title key used only to PROPOSE candidates (never to accept them):
    drops every bracket, ' - suffix', feat. tails, version words, punctuation."""
    if not isinstance(x, str):
        return ""
    x = asc(x)
    x = re.sub(r"\(.*?\)|\[.*?\]", " ", x)
    x = re.sub(r"\b(feat|ft|featuring)\b\.?.*$|\bf/.*$", " ", x)
    x = re.sub(r" - .*$", " ", x)
    x = re.sub(r"\b(remix|remaster(ed)?|version|edit)\b", " ", x)
    return re.sub(r"[^a-z0-9]", "", x)


def akey(x):
    return re.sub(r"[^a-z0-9]", "", asc(x)) if isinstance(x, str) else ""


def atoks(x):
    """set of artist tokens from a multi-artist credit string"""
    if not isinstance(x, str):
        return set()
    x = asc(x)
    x = re.sub(r"\(|\)", ",", x)
    parts = re.split(r",|&| and | ft\.? | feat\.? | featuring | x | with |w/|:", x)
    return {akey(p) for p in parts if akey(p)}


def slug(x):
    x = asc(x)
    x = re.sub(r"[^a-z0-9]+", "-", x).strip("-")
    return x
