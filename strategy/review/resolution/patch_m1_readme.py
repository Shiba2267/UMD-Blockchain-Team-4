p = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m1_projection/README.md"
L = open(p, encoding="utf-8").read().split("\n")
out = []
for x in L:
    if x.startswith("| `run_fit.py"):
        x = "| `run_predict.py [timing] [keep/mask]` | walk-forward predictions through `backtest.run_model` -> `preds_variants/`, `preds.parquet` (about 4 minutes per run) |"
    elif x.startswith("| `run_eval.py`"):
        x = "| `run_eval.py` | fixed evaluation suite of `backtest/report.py` (logged) -> `results/*.csv`, `RESULTS.md`; `--report-only` rebuilds the report |"
    elif x.startswith("| `verdict.md`"):
        x = "| `NOTES.md` | model notes inserted into `RESULTS.md`; `v1_archive/` holds the pre-review scripts and outputs |"
    elif x.startswith("| `raw_train.parquet`"):
        x = "| `raw_train[_<timing>][_mask].parquet` | uncalibrated training predictions per timing scenario and cell policy; the calibration step of `predict` reads them |"
    out.append(x)
open(p, "w", encoding="utf-8", newline="\n").write("\n".join(out))
