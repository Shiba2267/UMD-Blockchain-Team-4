R = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/backtest/"
s = open(R + "baselines.py", encoding="utf-8").read()
a = s.index('if __name__ == "__main__":'); b = s.index("def write_variants()")
main = s[a:b]
s = s[:a] + s[b:].rstrip("\n") + "\n\n\n" + main.rstrip("\n") + "\n"
open(R + "baselines.py", "w", encoding="utf-8", newline="\n").write(s)
s = open(R + "report.py", encoding="utf-8").read()
old = '''    for d in (ts, tr, pm):
        d["variant"] = d["variant"].fillna("")
'''
new = '''    def _blank(col):
        return col.astype(object).where(col.notna(), "")
    for d in (ts, tr, pm):
        d["variant"] = _blank(d["variant"])
    if len(later):
        later["variant"] = _blank(later["variant"])
'''
assert s.count(old) == 1; s = s.replace(old, new)
old = '''(later["variant"].fillna("") == "")]'''
assert s.count(old) == 1; s = s.replace(old, '''(later["variant"] == "")]''')
open(R + "report.py", "w", encoding="utf-8", newline="\n").write(s)
