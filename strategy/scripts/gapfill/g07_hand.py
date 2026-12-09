"""G07 hand-review decisions (2026-12-01). Everything here was decided by reading the actual Polymarket labels and the
candidate rows in data_ext/xwalk/work/review_dump.txt. The build script (g07_c_build.py) applies automatic rules first and
then these overrides; every automatic decision is also printed to the review dump, which was read in full.

Auto key = tbase(pm song) + '|' + akey(first credited pm artist).
"""

# ---- 1. label clusters that the automatic key splits or mis-parses -> final song_key
KEY_MERGE = {
    "earrings|malcomtodd": "earrings|malcolmtodd",                       # typo "Malcom Todd" (1 market)
    "ihatethatimadeyouloveme|arianagrande": "hatethatimadeyouloveme|arianagrande",  # label with a leading "i" (1 market)
    "drakedontoliver|solareclipse": "solareclipse|drake",                # label written "Artist - Song"
    "dracula|jennieremixtameimpala": "dracula|tameimpala",               # "Dracula - JENNIE Remix - Tame Impala & JENNIE"
    "statesidezaralarsson|pinkpantheress": "stateside|pinkpantheress",   # Spotify title of the same song
    "flowerinahurricane|tameimpala": "flowerinahurricane|justice",       # label that drops the lead artist Justice
    "lacancion|badbunny": "lacancion|jbalvin",                           # label credits only Bad Bunny; lead artist is J Balvin
    "ithoughtisawyourfacetoday|she": "ithoughtisawyourfacetoday|shehim",  # "She & Him" is one act
    "takemehome|oliviarodrigo": "takemehome4christmas|oliviarodrigo",
    "soeasy|oliviadean": "soeasytofallinlove|oliviadean",
    "morningdew|beyonce": "morningdewdonk|beyonce",
    "thechristmassong|natkingcole": "thechristmassongmerrychristmastoyou|natkingcole",
}

# ---- 2. canonical title / primary artist where the automatic choice (Spotify title + kworb lead artist) is not wanted
CANON = {
    "dracula|tameimpala": dict(title="Dracula", artist="Tame Impala"),
    "stateside|pinkpantheress": dict(title="Stateside", artist="PinkPantheress"),
    "wonderwall|oasis": dict(title="Wonderwall", artist="Oasis"),
    "thechristmassongmerrychristmastoyou|natkingcole": dict(title="The Christmas Song (Merry Christmas To You)", artist="Nat King Cole"),
    "lemonpoundcake|afroman": dict(title="Lemon Pound Cake", artist="Afroman"),
    "hatesleepingalone|drake": dict(title="Hate Sleeping Alone", artist="Drake"),
    "dontchart|cardib": dict(title="Don't Chart", artist="Cardi B"),
    "lacancion|jbalvin": dict(title="LA CANCIÓN", artist="J Balvin"),
    "flowerinahurricane|justice": dict(title="Flower In A Hurricane", artist="Justice"),
    "father|kanyewest": dict(title="FATHER", artist="Kanye West"),
    "expectations|oliviarodrigo": dict(title="expectations", artist="Olivia Rodrigo"),
}

# extra artist tokens accepted when matching other sources (aliases / lead artist not in the label)
ARTIST_ALIAS = {
    "father|kanyewest": ["ye"],
    "lacancion|jbalvin": ["jbalvin", "badbunny"],
    "flowerinahurricane|justice": ["justice"],
    "ithoughtisawyourfacetoday|shehim": ["shehim", "sheandhim"],
}
# extra loose title keys per song (other sources title the song differently)
EXTRA_TBASE = {
    "stateside|pinkpantheress": ["stateside", "statesidezaralarsson"],
    "hatethatimadeyouloveme|arianagrande": ["hatethatimadeyouloveme"],
    "solareclipse|drake": ["solareclipse"],
    "dracula|tameimpala": ["dracula"],
}

# ---- 3. Spotify track-id decisions that override the automatic role
# role: named_version = the chart row the Polymarket Spotify label names (re-issue ids of the same recording included)
#       other_version = same composition by the same act, but a separate Spotify chart row (remix / duet / solo / edit / re-record)
#       exclude       = not this song
TRACK_ROLE = {
    # Dracula: Spotify labels name the JENNIE Remix; original is a separate concurrent row
    "5yvVYFDUpbnjcnRBgjwTzM": ("dracula|tameimpala", "named_version", "Dracula - JENNIE Remix: the row named by the Spotify Global labels (Apr 2026)"),
    "1NXbNEAcPvY5G1xvfN57aA": ("dracula|tameimpala", "other_version", "original solo 'Dracula', concurrent separate row since 2026-02-06 (208 overlapping days with different values)"),
    "709ZIqPHyFOpx2QdjmeWAM": ("dracula|tameimpala", "other_version", "original solo 'Dracula', earlier track id (2025-10-01..2025-10-30)"),
    # expectations: all labels name the duet
    "3XmwAZpIMNpTJy8faw3ajD": ("expectations|oliviarodrigo", "named_version", "duet with Chappell Roan (from 2026-10-16): the version every Polymarket label names"),
    "4bkClAuofJULiaIZsuL3gT": ("expectations|oliviarodrigo", "other_version", "solo album track (from 2026-06-12); concurrent separate row, 12 overlapping days with different values"),
    # The Christmas Song: id/title switch between seasons
    "4cqLCCMzG6GQ9Bch2PBzFp": ("thechristmassongmerrychristmastoyou|natkingcole", "named_version", "'Remastered 1999' is the id charting in the 2026 season (first seen 2026-11-07); 2025 season id 4PS1e8... not seen after 2025-12-27"),
    "1fzIMn5fBCUIQuSYqc7VCw": ("thechristmassongmerrychristmastoyou|natkingcole", "other_version", "'Remastered 1999', second id seen only in undated listings"),
    # Wonderwall: the label says Remastered
    "79RUMZfMNMpqZnswovvTqv": ("wonderwall|oasis", "other_version", "plain 'Wonderwall' release id, only in undated listings; the label and the charting row are 'Wonderwall - Remastered'"),
    # Folded remix is a Max B track
    "7LjEX00sOEPXMhRBaGqgIU": ("folded|kehlani", "other_version", "'Folded - Remix' credited to Max B w/ Kehlani; one chart day (2025-12-22)"),
}

# songs for which remix-titled rows in radio / Apple sources belong to the same market song
ALLOW_VERSION_TITLES = {"dracula|tameimpala"}
APPLE_KEEP = {"202117984": "lastchristmas|wham"}   # 'Last Christmas (Single Version)' is the standard recording on Apple charts
APPLE_DROP = {
    "6764618336",   # 'Dracula (with JENNIE) [Instrumental]' - instrumental, from the G14 iTunes search
    "1537370270",   # 'Rain Dance' by Dave Ball - a different song returned by the G14 iTunes search for Raindance (Dave & Tems)
}
RADIO_DROP = set()

# ---- 4. seasonal / catalogue re-entry notes
SEASONAL = {
    "alliwantforchristmasisyou|mariahcarey": "christmas", "lastchristmas|wham": "christmas",
    "rockinaroundthechristmastree|brendalee": "christmas", "jinglebellrock|bobbyhelms": "christmas",
    "santatellme|arianagrande": "christmas", "itsthemostwonderfultimeoftheyear|andywilliams": "christmas",
    "letitsnowletitsnowletitsnow|deanmartin": "christmas", "thechristmassongmerrychristmastoyou|natkingcole": "christmas",
    "takemehome4christmas|oliviarodrigo": "christmas_new_release_2026",
    "thriller|michaeljackson": "halloween", "ghostbusters|rayparkerjr": "halloween",
}

# ---- 5. hand-written version-policy notes (appended to the automatic note)
POLICY = {
    "dracula|tameimpala": "TWO CONCURRENT SPOTIFY ROWS since 2026-02-06: original 'Dracula' and 'Dracula - JENNIE Remix'. The Spotify Global labels "
        "(Apr 2026) say 'JENNIE Remix' -> those markets resolve on the remix row only; never add the original. The Billboard labels "
        "('Dracula - Tame Impala & JENNIE') are the single Hot 100 entry that merges both versions (credit changed from 'Tame Impala' to "
        "'Tame Impala & JENNIE' on chart date 2026-04-04) -> for Billboard features add original + remix.",
    "expectations|oliviarodrigo": "TWO CONCURRENT SPOTIFY ROWS: solo album track (from 2026-06-12) and duet with Chappell Roan (from 2026-10-16). "
        "Every Polymarket label names the duet -> Spotify markets resolve on the duet row only. Billboard merges both into one entry (credit "
        "changed to 'Olivia Rodrigo & Chappell Roan' on chart date 2026-10-24) -> for Billboard features add solo + duet.",
    "stateside|pinkpantheress": "One song under two label styles: Spotify labels use the Spotify track title 'Stateside + Zara Larsson' (the remix, "
        "the only version with chart rows on disk); Billboard labels say 'Stateside' = Hot 100 entry 'PinkPantheress With Zara Larsson', which "
        "merges all versions. The solo original has no chart row in any on-disk source.",
    "wonderwall|oasis": "Label 'Wonderwall Remastered' = Spotify track 'Wonderwall - Remastered'. Billboard title is 'Wonderwall'.",
    "thechristmassongmerrychristmastoyou|natkingcole": "Track id AND title changed between seasons: 2025 season row is the original-title id, the 2026 "
        "season row so far is 'Remastered 1999'. No overlapping dates on disk -> treated as one row (max per date). Re-check in December 2026 "
        "that the two ids do not chart at the same time.",
    "rockinaroundthechristmastree|brendalee": "'Rerecorded Version' is a separate, much smaller Spotify row (1.9M vs 21.0M on 2025-12-24) and is NOT "
        "part of the market row. Whether Billboard merges it is not verified.",
    "thriller|michaeljackson": "'Thriller - 2003 Edit' charted as a separate row on 2026-10-31 (2.36M vs 6.61M for the main row); not part of the "
        "market row. Earlier id for the main recording seen 2025-10-29..2025-11-01.",
    "alliwantforchristmasisyou|mariahcarey": "'Original Version' id and the Justin Bieber 'SuperFestive!' duet are other releases, not the market row.",
    "lastchristmas|wham": "Covers with the same title (Ariana Grande, Carly Rae Jepsen, ...) chart every December and are different songs; always join "
        "on track id or title+artist. Audit note: our daily file sums to 87.63M for the week ending 2025-12-25 vs 85.80M on the weekly chart.",
    "babydoll|dominicfike": "A different song with the same title (Jamie Miller, 'Babydoll') is on the Hot 100 (2026-10-03..) and on Spotify charts "
        "at the same time -> title-only joins collide.",
    "lacancion|jbalvin": "Polymarket label credits only Bad Bunny; the track is J Balvin & Bad Bunny (kworb lists it under J Balvin).",
    "flowerinahurricane|justice": "Lead artist is Justice (feat. Tame Impala, SZA, King Gizzard & The Lizard Wizard); one label variant omits Justice.",
    "father|kanyewest": "Spotify/kworb credit 'Kanye West'; Billboard and kworb radio credit 'Ye & Travis Scott' / 'Ye'.",
    "golden|huntrx": "Billboard credit is 'HUNTR/X: EJAE, Audrey Nuna & REI AMI'. The David Guetta REM/X is a separate release and is excluded "
        "(the iTunes search in calendar/releases.csv returned the REM/X id for this song).",
    "folded|kehlani": "'Folded - Remix' (Max B w/ Kehlani) is a separate row, excluded.",
    "lemonpoundcake|afroman": "No Spotify track id, Hot 100 row, radio row or Apple id for this song in any on-disk source; listed in 3 markets "
        "(2026-03-27..2026-04-04), never won.",
    "hatesleepingalone|drake": "No Spotify track id on disk; not in the kworb Drake song list (top 500 by streams) fetched 2026-12-01. Listed only in "
        "the sealed Spotify US 2026-11-20 event.",
    "dontchart|cardib": "Track id found only on the kworb Cardi B artist page (fetched 2026-12-01); the song never entered a chart page on disk, so "
        "there are no dated stream rows.",
    "popit|gunna": "Track id appears only in undated listings (kworb artist page / track page); no dated stream rows on disk.",
    "beautyandabeat|justinbieber": "Four label spellings (with/without Nicki Minaj credit) - one recording.",
    "hatethatimadeyouloveme|arianagrande": "Three label spellings incl. one with a leading 'i' - one recording.",
}

# ---- 6. review-flag overrides: song_key -> (flag, extra codes)
REVIEW = {
    "lemonpoundcake|afroman": ("unresolved", "no_ids_in_any_source"),
    "hatesleepingalone|drake": ("unresolved", "no_spotify_id"),
}

# ---- 7. release dates passed through from calendar/releases.csv (G14) that the review found wrong or doubtful
REL_DROP = {
    "raindance|dave": "G14 matched 'Rain Dance' by Dave Ball (2020-11-07) - a different song; release date blanked",
}
REL_SUSPECT = {
    "billiejean|michaeljackson": "1966-01-01 cannot be right for this recording (Thriller album, 1982; single 1983)",
    "popit|gunna": "2020-03-06 is doubtful: first Hot 100 week is 2026-10-24 and kworb shows 14.3M lifetime streams on 2026-12-01",
    "golden|huntrx": "date is for the song, but the G14 iTunes row is the David Guetta REM/X",
}
