"""Walk-forward predictions of m3_market_blend on the TRAINING events.

    python run_predict.py [timing=base] [policy=keep]      ->  preds_variants/preds_<timing>_<policy>.parquet
                                                               (base / keep is also written to preds.parquet)
Timings: base, d30, d60, late (backtest/grid.py TIMINGS). Policies: keep, mask. Holdout events are never passed."""
import subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.exit(subprocess.run([sys.executable, "-m", "backtest.run_model", "m3_market_blend", *sys.argv[1:]], cwd=str(ROOT)).returncode)
