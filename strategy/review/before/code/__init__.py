"""Backtest harness for Polymarket weekly "Spotify Global #1 / #2 song" markets.

Usage (with ``strategy/`` on sys.path)::

    from backtest import data, pit, grid, baselines
    from backtest.evaluate import evaluate, Rule

See ``strategy/backtest/README.md`` for the interface and the walk-forward protocol.
"""
from . import data, pit, grid, evaluate, baselines  # noqa: F401
from .data import HOLDOUT_UNLOCK, HoldoutSealedError  # noqa: F401
from .evaluate import Rule  # noqa: F401

__all__ = ["data", "pit", "grid", "evaluate", "baselines", "Rule", "HOLDOUT_UNLOCK", "HoldoutSealedError"]
