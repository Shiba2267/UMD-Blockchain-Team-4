"""Walk-forward predictions of one model on the TRAINING events for one timing scenario and one approx policy.

    python -m backtest.run_model <model_dir> [timing=base] [policy=keep] [variant]

Writes strategy/models/<model_dir>/preds_variants/preds_<timing>_<policy>[_<variant>].parquet; the base / keep run
is also copied to strategy/models/<model_dir>/preds.parquet (the harness contract).

- The timing scenario is passed to the model through the environment variable BT_TIMING, which
  ``grid.load_grid()`` reads: the model code is unchanged and sees the grid of that scenario.
- PYTHONHASHSEED is pinned to 0 (the process restarts itself once if needed) so that a re-run is bit-identical.
- Holdout events are never passed: ``data.load_events()`` strips them.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import time
from pathlib import Path


def main(argv):
    model_dir = argv[0]
    timing = argv[1] if len(argv) > 1 else "base"
    policy = argv[2] if len(argv) > 2 else "keep"
    variant = argv[3] if len(argv) > 3 else ""
    if os.environ.get("PYTHONHASHSEED") != "0" or os.environ.get("BT_TIMING", "base") != timing:
        env = dict(os.environ, PYTHONHASHSEED="0", BT_TIMING=timing)
        sys.exit(subprocess.run([sys.executable, "-m", "backtest.run_model", *argv], env=env,
                                cwd=str(Path(__file__).resolve().parents[1])).returncode)

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    from backtest import data, grid

    assert grid.active_timing() == timing
    mdir = root / "models" / model_dir
    sys.path.insert(0, str(mdir))
    spec = importlib.util.spec_from_file_location(f"{model_dir}_model", mdir / "model.py")
    M = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(M)

    ev = data.load_events()
    assert not ev["is_holdout"].any()
    ids = ev["event_id"].tolist()
    g = grid.load_grid()
    t0 = time.time()
    kw = {"approx_policy": policy}
    if variant:
        kw["variant"] = variant
    if hasattr(M, "fit") and "force" in M.fit.__code__.co_varnames and "approx_policy" in M.fit.__code__.co_varnames:
        M.fit(approx_policy=policy, force=True, verbose=False)      # m1: refresh the raw-prediction cache
    preds = M.predict(ids, **kw)
    assert not preds["event_id"].isin(data.holdout_event_ids()).any()
    assert preds["p_model"].between(0, 1).all()
    if "p_other" in preds.columns:
        s = preds.groupby(["event_id", "feed", "days_known"]).agg(s=("p_model", "sum"), o=("p_other", "first"))
        assert ((s["s"] + s["o"] - 1).abs() < 1e-6).all(), "listed probabilities + Other do not sum to 1"
    keys = ["event_id", "market_id", "feed", "days_known"]
    n_grid = len(g[g["tradable"] & g["mid"].notna()])
    n_match = len(g.merge(preds[keys], on=keys))
    out = mdir / "preds_variants"
    out.mkdir(exist_ok=True)
    name = f"preds_{timing}_{policy}" + (f"_{variant}" if variant else "") + ".parquet"
    preds["timing"] = timing
    preds.to_parquet(out / name, index=False)
    if timing == "base" and policy == "keep" and not variant:
        preds.to_parquet(mdir / "preds.parquet", index=False)
    print(f"{model_dir} {timing} {policy} {variant or '-'}: {len(preds)} rows, {preds['event_id'].nunique()} events, "
          f"grid rows {n_grid}, matched {n_match}, {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
