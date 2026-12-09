import pathlib
p = pathlib.Path(r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m2_dynamics/model.py")
s = p.read_text(encoding="utf-8")
a = """    sig_c = float(np.std(dc)) if len(dc) > 20 else float(np.std(res))
    sig_i = float(np.std(di)) if len(di) > 50 else float(np.std(res))
"""
b = """    rob = lambda v: float(1.4826 * np.median(np.abs(v - np.median(v))))     # robust scale (MAD)
    sig_c = rob(dc) if len(dc) > 20 else rob(res)
    sig_i = rob(di) if len(di) > 50 else rob(res)
"""
assert a in s; s = s.replace(a, b)
p.write_text(s, encoding="utf-8")
