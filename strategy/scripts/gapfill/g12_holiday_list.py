"""G12 shared: hand-curated list of perennial holiday tracks + matching helper.
A row is flagged holiday when its normalised title (lower-case, accents stripped, everything except a-z0-9 removed,
Spotify ' - Remastered ...' style suffixes dropped) starts with one of the keys below (or equals it, for the 'exact' keys,
which additionally require an artist keyword because the bare title is ambiguous).
holiday_song = canonical song name (cover versions of the same song share it); the artist stays in its own column.
A second, weaker flag `holiday_keyword` marks titles containing a seasonal word that are NOT on the curated list (for review).
"""
import re, unicodedata

# (key, canonical song name, match mode, required artist keyword or None)
CURATED = [
    ("alliwantforchristmasisyou", "All I Want for Christmas Is You", "prefix", None),
    ("lastchristmas", "Last Christmas", "prefix", None),
    ("rockinaroundthechristmastree", "Rockin' Around the Christmas Tree", "prefix", None),
    ("jinglebellrock", "Jingle Bell Rock", "prefix", None),
    ("santatellme", "Santa Tell Me", "prefix", None),
    ("underneaththetree", "Underneath the Tree", "prefix", None),
    ("itsbeginningtolookalotlikechristmas", "It's Beginning to Look a Lot Like Christmas", "prefix", None),
    ("snowman", "Snowman", "exact", "sia"),
    ("ahollyjollychristmas", "A Holly Jolly Christmas", "prefix", None),
    ("hollyjollychristmas", "A Holly Jolly Christmas", "prefix", None),
    ("itsthemostwonderfultimeoftheyear", "It's the Most Wonderful Time of the Year", "prefix", None),
    ("feliznavidad", "Feliz Navidad", "prefix", None),
    ("letitsnow", "Let It Snow! Let It Snow! Let It Snow!", "prefix", None),
    ("thechristmassong", "The Christmas Song", "prefix", None),
    ("sleighride", "Sleigh Ride", "prefix", None),
    ("runrudolphrun", "Run Rudolph Run", "prefix", None),
    ("christmasbabypleasecomehome", "Christmas (Baby Please Come Home)", "prefix", None),
    ("whitechristmas", "White Christmas", "prefix", None),
    ("bluechristmas", "Blue Christmas", "prefix", None),
    ("happyholiday", "Happy Holiday / The Holiday Season", "prefix", None),
    ("santababy", "Santa Baby", "prefix", None),
    ("jinglebells", "Jingle Bells", "prefix", None),
    ("herecomessantaclaus", "Here Comes Santa Claus", "prefix", None),
    ("rudolphtherednosedreindeer", "Rudolph the Red-Nosed Reindeer", "prefix", None),
    ("theresnoplacelikehomefortheholidays", "(There's No Place Like) Home for the Holidays", "prefix", None),
    ("homefortheholidays", "(There's No Place Like) Home for the Holidays", "prefix", None),
    ("christmastimeishere", "Christmas Time Is Here", "prefix", None),
    ("pleasecomehomeforchristmas", "Please Come Home for Christmas", "prefix", None),
    ("littlesaintnick", "Little Saint Nick", "prefix", None),
    ("wonderfulchristmastime", "Wonderful Christmastime", "prefix", None),
    ("likeitschristmas", "Like It's Christmas", "prefix", None),
    ("mistletoe", "Mistletoe", "exact", "bieber"),
    ("santaclausiscomintotown", "Santa Claus Is Comin' to Town", "prefix", None),
    ("santaclausiscomingtotown", "Santa Claus Is Comin' to Town", "prefix", None),
    ("youreameanonemrgrinch", "You're a Mean One, Mr. Grinch", "prefix", None),
    ("thischristmas", "This Christmas", "prefix", None),
    ("merrychristmas", "Merry Christmas (Ed Sheeran & Elton John)", "exact", "sheeran"),
    ("happyxmas", "Happy Xmas (War Is Over)", "prefix", None),
    ("haveyourselfamerrylittlechristmas", "Have Yourself a Merry Little Christmas", "prefix", None),
    ("deckthehalls", "Deck the Halls", "prefix", None),
    ("drivinghomeforchristmas", "Driving Home for Christmas", "prefix", None),
    ("dotheyknowitschristmas", "Do They Know It's Christmas?", "prefix", None),
    ("fairytaleofnewyork", "Fairytale of New York", "prefix", None),
    ("merrychristmaseveryone", "Merry Christmas Everyone", "prefix", None),
    ("stepintochristmas", "Step Into Christmas", "prefix", None),
    ("christmastreefarm", "Christmas Tree Farm", "prefix", None),
    ("winterwonderland", "Winter Wonderland", "prefix", None),
    ("babyitscoldoutside", "Baby It's Cold Outside", "prefix", None),
    ("linusandlucy", "Linus and Lucy", "prefix", None),
    ("melekalikimaka", "Mele Kalikimaka", "prefix", None),
    ("isawmommykissingsantaclaus", "I Saw Mommy Kissing Santa Claus", "prefix", None),
    ("youmakeitfeellikechristmas", "You Make It Feel Like Christmas", "prefix", None),
    ("cozylittlechristmas", "Cozy Little Christmas", "prefix", None),
    ("christmaslights", "Christmas Lights", "prefix", None),
    ("iwishitcouldbechristmaseveryday", "I Wish It Could Be Christmas Everyday", "prefix", None),
]
N_CURATED_SONGS = len({c[1] for c in CURATED})
KEYWORD = re.compile(r"christmas|xmas|santa|navidad|jingle|sleigh|mistletoe|reindeer|rudolph|grinch|noel|snow|holiday|"
                     r"winter wonderland|feliz|silent night|little drummer|frosty|merry|yule|carol of|o holy night|joy to the world")


def _asc(x):
    x = unicodedata.normalize("NFKD", str(x))
    return "".join(c for c in x if not unicodedata.combining(c)).lower()


def nkey(title):
    x = _asc(title)
    x = re.sub(r"\s+-\s+.*$", "", x)      # Spotify suffixes: ' - Remastered 2006', ' - Single Version'
    return re.sub(r"[^a-z0-9]", "", x)


def holiday_song(title, artist=""):
    """canonical curated holiday song name, or None"""
    k = nkey(title); a = re.sub(r"[^a-z0-9]", "", _asc(artist))
    for key, name, mode, art in CURATED:
        if mode == "prefix" and k.startswith(key):
            return name
        if mode == "exact" and k == key and (art is None or art in a):
            return name
    return None


def keyword_hit(title):
    return bool(KEYWORD.search(_asc(title)))
