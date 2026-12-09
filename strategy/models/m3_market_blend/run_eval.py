"""Standard evaluation suite + RESULTS.md for m3_market_blend (training events; every call is logged).

    python run_eval.py                 run the fixed list of evaluate() calls (backtest/report.py) and write RESULTS.md
    python run_eval.py --report-only   rebuild RESULTS.md from results/*.csv without evaluating
    python run_eval.py --no-log        smoke test (nothing appended to the comparisons log)
Needs the prediction files of run_predict.py for base/keep, base/mask and d30, d60, late."""
import subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.exit(subprocess.run([sys.executable, "-m", "backtest.report", "m3_market_blend", *sys.argv[1:]], cwd=str(ROOT)).returncode)
