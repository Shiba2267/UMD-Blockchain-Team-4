"""G16 step 4: record the hand-check of the regex extraction (done 2026-12-01 by reading raw_sentence against the numbers)
-> data_ext/billboard/article_components_review.csv, which g16_article_parse.py applies on every run.
Scope of the hand-check: every '#1 song Streams, Airplay & Sales' sentence (62 weeks) and every row matched to Hot 100 rank 2,
plus rows that could not be matched to a Hot 100 title. Other ranks are NOT reviewed.
The review file is keyed by chart_date + paragraph_no + the first 40 characters of raw_sentence, so it survives re-runs
as long as the cached article HTML is unchanged. Existing review rows are kept; add new weeks by hand (verdict column)."""
import os, sys, pandas as pd, numpy as np
S = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
B = os.path.join(S, "data_ext", "billboard")
c = pd.read_csv(os.path.join(B, "article_components_auto.csv"))
c["key"] = c.chart_date + "|" + c.paragraph_no.astype(str) + "|" + c.raw_sentence.str[:40]
REVIEWED_THROUGH = "2026-12-05"
main = c[(c.is_no1_components_section) & (c.hot100_rank == 1) & (c.n_metrics >= 2) & (c.chart_date <= REVIEWED_THROUGH)]
rows = {k: dict(verdict="ok", note="") for k in main.key}


def find(cd, starts):
    x = c[(c.chart_date == cd) & c.raw_sentence.str.startswith(starts)]
    assert len(x) == 1, (cd, starts, len(x))
    return x.key.iloc[0]


def setv(cd, starts, verdict, note="", **kw):
    rows[find(cd, starts)] = dict(verdict=verdict, note=note, **kw)


# --- corrections on #1 rows
setv("2026-10-17", "“Patient Zero,” on Republic Records, totaled 17.4", "fix", "article gives 8,000 downloads (down 88%) AND 134,000 first-week CD copies; sales_units set to the sum (my addition); sales_pct is for downloads only",
     set_sales_units=142000, set_sales_digital_units=8000, set_sales_physical_units=134000)
setv("2026-10-24", "“Patient Zero,” on Republic Records, totaled 12.8", "fix", "article gives 27,000 downloads (up 246%) AND 151,000 physical copies (up 12%); sales_units set to the sum (my addition); sales_pct is for downloads only",
     set_sales_units=178000, set_sales_digital_units=27000, set_sales_physical_units=151000)
setv("2026-02-28", "“Opalite” drew 11.4 million", "fix", "same article: of the 168,000, 144,000 physical and 24,000 digital", set_sales_digital_units=24000, set_sales_physical_units=144000)
setv("2026-06-20", "“I Knew It, I Knew You,” on Pixar", "ok", "article adds 'It also sold 17,000 via three CD single options'; unclear whether the 87,000 includes them")
setv("2026-01-17", "“The Fate of Ophelia” drew 18.4 million", "ok", "article text says 'Dec. 26-Jan. 1' (same range as the previous week's article) but the figures are week-over-week vs the 01-10 article (30,000 -> 11,000 = down 63%), so this is the Jan. 2-8 week; date range in the article looks like a typo")
# --- rank-2 rows read and accepted
for cd, st in [("2025-10-04", "It tacks on a 15th week"), ("2025-10-11", "It posts a 16th week"), ("2025-12-13", "It tallied 33.2 million"),
               ("2026-01-17", "It logs a 25th week"), ("2026-02-14", "Olivia Dean’s “Man I Need” holds"), ("2026-02-14", "It’s also up 30%"),
               ("2026-04-11", "It leads Digital Song Sales"), ("2026-05-09", "It tops Radio Songs for an 11th"), ("2026-08-08", "Released July 24, it starts"),
               ("2026-10-31", "Tate McRae’s “Housewife” launches"), ("2026-11-07", "It posts a second week at No. 1 on Streaming"), ("2026-11-14", "The song soared to 17.4")]:
    setv(cd, st, "ok")
# --- wrong song / wrong period / not a single-song weekly total
setv("2025-10-18", "Also notably, the song blasts in", "duplicate", "same 92.5M as the main sentence")
setv("2025-10-18", "The start of “The Fate of Ophelia”", "duplicate", "same 92.5M as the main sentence")
setv("2025-10-18", "The sum surpasses the 76.4", "reject", "figure is Post Malone 'I Had Some Help' first week 2024")
setv("2025-10-18", "Meanwhile, cuts from The Life", "reject", "49.1M is the album's title track, not this song")
setv("2025-10-18", "Combined, the 12 tracks", "reject", "album total of 12 tracks")
setv("2025-10-18", "Plus, each of the 12 songs", "reject", "lower bound for 12 songs")
setv("2025-10-25", "A week earlier, “The Fate", "reject", "previous week's figure")
setv("2025-10-25", "With 49.1 million in its second", "reject", "40M is a threshold, not a total")
setv("2025-10-25", "Since September 2020, “The Fate", "reject", "40M is a threshold, not a total")
setv("2026-02-28", "Of the 168,000 sales for", "reject", "split of the #1 song's sales; folded into the main row")
setv("2026-06-20", "It also sold 17,000 via three CD", "reject", "detail of the #1 song's sales; see note on the main row")
setv("2026-08-15", "Ariana Grande’s “Hate That I Made You Love Me” surges 8-2", "fix", "figures belong to 'her new set's title cut' debuting at No. 4 (Petal), not to the No. 2 song",
     set_hot100_rank=4, set_hot100_title="Petal", set_hot100_artist="Ariana Grande")
setv("2025-11-15", "It rebounds a spot for a 12th week atop Streaming", "ok")
setv("2026-04-04", "It also posts a fifth week atop Streaming", "ok")
setv("2026-07-04", "(It has the most total sales for the week: 41,000", "fix", "41,000 total, 35,000 of them vinyl", set_sales_physical_units=35000)
setv("2026-10-24", "It concurrently ties Mariah Carey", "fix", "the Streaming Songs figure is for the No. 2 song 'Choosin' Texas' (subject of the paragraph), not the Mariah Carey title quoted in the sentence",
     set_hot100_rank=2, set_hot100_title="Choosin' Texas", set_hot100_artist="Ella Langley")

out = pd.DataFrame([dict(key=k, **v) for k, v in rows.items()])
out[["chart_date", "paragraph_no", "sentence_prefix"]] = out.key.str.split("|", n=2, expand=True)
out["reviewed_on"] = "2026-12-01"
cols = ["chart_date", "paragraph_no", "sentence_prefix", "verdict", "note", "set_hot100_rank", "set_hot100_title", "set_hot100_artist",
        "set_sales_units", "set_sales_digital_units", "set_sales_physical_units", "reviewed_on"]
for k in cols:
    if k not in out: out[k] = np.nan
out = out[cols].sort_values(["chart_date", "paragraph_no"])
p = os.path.join(B, "article_components_review.csv")
if os.path.exists(p) and "--force" not in sys.argv:
    old = pd.read_csv(p, dtype=str); k_old = set(old.chart_date + "|" + old.paragraph_no + "|" + old.sentence_prefix)
    new = out[~(out.chart_date + "|" + out.paragraph_no.astype(str) + "|" + out.sentence_prefix).isin(k_old)]
    out = pd.concat([old, new.astype(str).replace("nan", "")], ignore_index=True)
out.to_csv(p, index=False, encoding="utf-8-sig")
print("review rows:", len(out), out.verdict.value_counts().to_dict())
