import pathlib, re
d = pathlib.Path(r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m2_dynamics")
a = (d / "RESULTS_auto.md").read_text(encoding="utf-8")
t = (d / "RESULTS_tail.md").read_text(encoding="utf-8")
old = "four full prediction runs; the structural fixes between them were made on stream-forecast diagnostics only"
assert old in a
a = a.replace(old, "three full prediction runs plus one masked run; the structural fixes between them were made on stream-forecast and outcome-label diagnostics only")
a = re.sub(r"\| (\d)\.000 \| (\d+)\.000 \|", r"| \1 | \2 |", a)
head = ("**Verdict: no evidence of a tradable edge on the training events.** Log loss vs the market mid on coherent books: "
        "fast 0.0476 vs 0.0557 (diff -0.0081, 95% CI -0.033..+0.011), kworb 0.0533 vs 0.0521 (diff +0.0012, CI -0.019..+0.018). "
        "P&L per share is +2.5c to +6.3c across the four thresholds, two feeds and two triggers, and all 16 intervals span zero. "
        "Details in sections 2-4, the blunt reading in section 7.\n")
i = a.index("## 1. What the model does")
(d / "RESULTS.md").write_text(a[:i] + head + "\n" + a[i:] + "\n" + t, encoding="utf-8")
print(len((d / "RESULTS.md").read_text(encoding="utf-8").splitlines()))
