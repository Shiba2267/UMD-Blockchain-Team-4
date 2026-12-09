import pathlib
p = pathlib.Path(r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m2_dynamics/model.py")
s = p.read_text(encoding="utf-8")
a = """            o["n_pool_weeks"] = n_w if fit["ok"] else 0
"""
b = """            o["n_pool_weeks"] = n_w if fit["ok"] else 0
            lset = set(listed_keys)
            unl = [(psim[c], keys[i]) for c, i in enumerate(uni) if keys[i] not in lset]
            if k == 0:
                unl.append((psim[-1], "<unseen new release>"))
            bu = max(unl) if unl else (0.0, "")
            o["top_unlisted_key"], o["top_unlisted_p"] = bu[1], float(bu[0])
            if bu[1] in info:
                o["top_unlisted_engine"], o["top_unlisted_p50"] = info[bu[1]][0], info[bu[1]][3]
            else:
                o["top_unlisted_engine"], o["top_unlisted_p50"] = "", np.nan
"""
assert a in s; s = s.replace(a, b)
p.write_text(s, encoding="utf-8")
