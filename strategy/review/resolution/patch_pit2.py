p = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/backtest/pit.py"
s = open(p, encoding="utf-8").read()
old = '''    wk = wk[~(wk["flag"].eq("missing") & ~wk["song_key"].isin(listed.index))]
'''
new = '''    # (cells masked by approx_policy are kept: they exist for any song, listed or not)
    wk = wk[~(wk["flag"].eq("missing") & ~wk["method"].eq("masked_derived_approx")
              & ~wk["song_key"].isin(listed.index))]
'''
assert s.count(old) == 1
s = s.replace(old, new)
open(p, "w", encoding="utf-8", newline="\n").write(s)
