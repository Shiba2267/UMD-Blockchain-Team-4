R = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/backtest/"
s = open(R + "report.py", encoding="utf-8").read()
a = s.index('''    v.append("**There is no evidence of a tradable edge.** See sections 4-6''')
b = s.index('''    L += [f"- {x}" for x in v]''')
new = '''    # fast feed = upper bound: say what its primary-rule cell is and what is left of it under each stress
    fp = _sel(ts[base], rule_name="primary", threshold=0.05, feed="fast", segment="all")
    if fp is not None and not pd.isna(fp["n_trades"]) and fp["n_trades"] > 0:
        def cell(r):
            if r is None or pd.isna(r["n_trades"]) or r["n_trades"] == 0:
                return "no trade"
            return (f"{int(r['n_trades'])} trades, ${r['pnl_usd']:+.0f} on ${r['cost_usd']:.0f}, per dollar "
                    + _ci(r['pnl_per_dollar'], r['pnl_per_dollar_lo'], r['pnl_per_dollar_hi'], '{:+.2f}', n_weeks=r['n_weeks'])
                    + f", p {_p(r['p_value'])}")
        parts = [f"**Fast feed, same rule (upper bound, not a result):** {cell(fp)}, {int(fp['n_wins'])} wins."]
        for sg, lab in (("ex_largest_market", "Without its largest market"),
                        ("ex_repricing_after_decision", "Without decisions that were followed the same day by the market's main repricing")):
            r = _sel(ts[base], rule_name="primary", threshold=0.05, feed="fast", segment=sg)
            if r is not None:
                parts.append(f"{lab}: {cell(r)}.")
        for tm in TIMINGS_EXTRA:
            r = _sel(ts, timing=tm, policy="keep", variant="", rule_name="primary", threshold=0.05, feed="fast", segment="all")
            parts.append(f"Decision at {TIMING_LABEL[tm].split(' / ')[0].replace('fast ', '')} UTC: {cell(r)}.")
        v.append(" ".join(parts))
    hmin = holm(allb["p_value"]).min() if len(allb) else np.nan
    prim_sig = (prt is not None and not pd.isna(prt.get("pnl_per_dollar_lo", np.nan))
                and (prt["pnl_per_dollar_lo"] > 0 or prt["pnl_per_dollar_hi"] < 0))
    fore_sig = pr is not None and pr["logloss_diff_hi"] < 0
    if not prim_sig and not fore_sig and not (hmin < 0.05):
        v.append("**Conclusion: no evidence of a tradable edge.** Neither pre-declared primary cell is distinguishable "
                 "from zero and no secondary trading cell survives the Holm adjustment. Positive fast-feed cells need "
                 "the unobserved 14:15 UTC release and shrink when the decision is delayed; the stake that the tape "
                 "would actually have filled is a few hundred dollars over the whole year. Sections 3-6 show how each "
                 "dollar number depends on the decision time and on single positions.")
    else:
        v.append("**Conclusion:** at least one pre-declared or Holm-adjusted cell excludes zero (see above). Read "
                 "sections 3-6 before treating it as an edge: decision-time delay, largest position, total stake.")
'''
s = s[:a] + new + s[b:]
old = r'''position like a $100 one.\n")'''
assert s.count(old) == 1
s = s.replace(old, r'''position like a $100 one. The per-dollar interval is a linearised ratio interval: when one week holds "
             "most of the stake it is too narrow, so read it together with the interval of total P&L and the leave-out "
             "rows of section 5.\n")''')
open(R + "report.py", "w", encoding="utf-8", newline="\n").write(s)
print("ok")
