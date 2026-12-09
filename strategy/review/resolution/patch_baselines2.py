p = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/backtest/baselines.py"
s = open(p, encoding="utf-8").read()
a = s.index("# Rules run for every reference predictor")
b = s.index("def write_variants()")
new = '''def run_all(save: bool = True, log: bool = True) -> dict:
    """Reference predictors through the standard suite of ``backtest.report`` (same evaluate() calls as every
    model), plus the audit section 3 reproduction and the late-favourite reference."""
    from . import report
    res = {}
    write_variants()
    for name in ("baseline_mid", "baseline_rank_rule"):
        res[name] = report.run(name, log=log)
    tab, rows = audit_section3()
    tab_s, rows_s = audit_section3(strict=True, universe="listed_at_t")
    cmp_tab, diff = compare_with_audit(tab, rows)
    fav = late_favourite(grid_mod.load_grid(timing="base"))
    res.update(audit_table=cmp_tab, audit_rows=rows, audit_table_strict=tab_s, audit_rowdiff=diff, late_favourite=fav)
    if save:
        data.OUT.mkdir(parents=True, exist_ok=True)
        cmp_tab.to_csv(data.OUT / "baseline_audit_section3.csv", index=False)
        tab_s.to_csv(data.OUT / "baseline_audit_section3_strict.csv", index=False)
        rows.to_csv(data.OUT / "baseline_audit_section3_rows.csv", index=False)
        diff.to_csv(data.OUT / "baseline_audit_section3_rowdiff.csv", index=False)
        fav.to_csv(data.OUT / "baseline_late_favourite.csv", index=False)
    return res


if __name__ == "__main__":
    r = run_all(log="--no-log" not in __import__("sys").argv)
    with pd.option_context("display.width", 280, "display.max_columns", 60, "display.float_format", "{:.3f}".format):
        print("== audit section 3 reproduction (coherent books, mids)"); print(r["audit_table"].to_string(index=False))
        print("== late favourite"); print(r["late_favourite"].to_string(index=False))
        print("reference RESULTS.md: models/baseline_mid/RESULTS.md, models/baseline_rank_rule/RESULTS.md")


'''
s = s[:a] + new + s[b:]
open(p, "w", encoding="utf-8", newline="\n").write(s)
print("ok")
