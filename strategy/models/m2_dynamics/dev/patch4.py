import pathlib
p = pathlib.Path(r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m2_dynamics/model.py")
s = p.read_text(encoding="utf-8")
# (1) off-chart days for every song when the day's chart is a full Top 200
a = """                for d in range(k):                      # known-off-chart days with an upper bound
                    if not present[d] and off[i, d] and np.isfinite(ub[i, d]):
                        Ksim = Ksim + ub[i, d] * rng.uniform(0.5, 1.0, N_SIMS)
                        cover.remove(d)
"""
b = """                for d in range(k):                      # known days below the Top 200: bounded by that day's #200
                    if present[d]:
                        continue
                    bound = ub[i, d] if np.isfinite(ub[i, d]) else (day200[d] if (off[i, d] or full_day[d]) else np.nan)
                    if (off[i, d] or full_day[d]) and np.isfinite(bound):
                        Ksim = Ksim + bound * rng.uniform(0.5, 1.0, N_SIMS)
                        cover.remove(d)
"""
assert a in s; s = s.replace(a, b)
a = """            hol = np.array([is_holiday(title.get(s, ""), artist.get(s, "")) for s in keys])
"""
b = """            day200 = np.array([np.nanmin(block[:, 14 + d]) if np.isfinite(block[:, 14 + d]).any() else np.nan
                               for d in range(7)])
""" + a
assert a in s; s = s.replace(a, b)
# (2) strongly trending songs: wow baseline not applicable -> run-rate engine
a = """                if logR is None and fit["ok"] and regime != "debut" and np.isfinite(Bcur[i]) and Bcur[i] > 0 \
                        and present.all() and n_cov == 7 - k:"""
b = """                trending = bool(np.isfinite(gcur[i]) and abs(gcur[i] - gmed_now) > TREND_MAX)
                if logR is None and fit["ok"] and regime != "debut" and np.isfinite(Bcur[i]) and Bcur[i] > 0 \
                        and present.all() and n_cov == 7 - k and not trending:"""
assert a in s; s = s.replace(a, b)
a = """                        infl = 1.0 if (present.all() and n_cov == 7 - k and regime in
                                       ("post_debut_wk2", "post_debut_wk3_4", "incumbent")) else INFL_RUNRATE_IMPUTED"""
b = """                        infl = 1.0 if (present.all() and n_cov == 7 - k and not trending and regime in
                                       ("post_debut_wk2", "post_debut_wk3_4", "incumbent")) else INFL_RUNRATE_IMPUTED"""
assert a in s; s = s.replace(a, b)
a = """                    engine = "runrate_analog"
"""
b = """                    engine = "runrate_trending" if (trending and present.all() and n_cov == 7 - k) else "runrate_analog"
"""
assert a in s; s = s.replace(a, b)
a = """    xi = x[(x["bucket"] == "inc") & np.isfinite(x["e_w"]) & np.isfinite(x["ge"])]"""
b = """    x.loc[x["ge"].abs() > TREND_MAX, ["e_w", "ge"]] = np.nan        # trending songs are handled by the run-rate engine
    xi = x[(x["bucket"] == "inc") & np.isfinite(x["e_w"]) & np.isfinite(x["ge"])]"""
assert a in s; s = s.replace(a, b)
a = """INFL_CAT = 1.25
"""
b = """INFL_CAT = 1.25
TREND_MAX = 0.25                            # |log wow ratio - chart median| above this: wow baseline not used
"""
assert a in s; s = s.replace(a, b)
p.write_text(s, encoding="utf-8")
