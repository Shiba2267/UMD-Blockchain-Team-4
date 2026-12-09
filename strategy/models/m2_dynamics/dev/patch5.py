import pathlib
p = pathlib.Path(r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m2_dynamics/model.py")
s = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
s = s.replace("\r\n", "\n")
def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:60])
    s = s.replace(a, b)
rep('''                elif not hist28[i] and first[i] > 10 ** 5:
                    regime = "no_data"
''', '''                elif not hist28[i] and inwk_fin[i].any() and not (hol[i] and hol_season):
                    regime = "reentry_spike"        # back on the chart after 28+ days away: treated like a debut
                elif not hist28[i] and first[i] > 10 ** 5:
                    regime = "no_data"
''')
rep('''                if logR is None and regime == "debut" and present.any() and skey not in cat_keys:''',
    '''                if logR is None and regime in ("debut", "reentry_spike") and present.any() and skey not in cat_keys:''')
rep('''                        if regime == "debut":
                            infl = 2.0''', '''                        if regime in ("debut", "reentry_spike"):
                            infl = 2.0''')
p.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("ok")
