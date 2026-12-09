"""Tape-based fill engine.

A simulated order can only take liquidity that a real taker took AFTER the decision time, at that taker's own
price, in time order, and only while the price is still inside the order's limit:

    Yes buy : taker fills that ADD Yes exposure (BUY Yes, or the mirrored SELL No), Yes-equivalent price
    No buy  : taker fills that REDUCE Yes exposure (BUY No, or the mirrored SELL Yes), price = 1 - Yes price

For each eligible fill we take ``participation`` x its size until the stake is spent. A fill whose price is above
the limit is skipped (the price has moved away). This replaces the 60-minute VWAP of the first harness version,
which handed the simulation the average price of an informed sweep that started after the decision time and
booked positions at prices the rule would not have paid (review findings on execution).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import data

_NS = "datetime64[ns]"


class TapeIndex:
    """Taker fills per market, sorted by time, split by Yes direction."""

    def __init__(self, tape: pd.DataFrame):
        self.by = {}
        self.all_ts = {}
        t = tape.sort_values("ts_utc", kind="stable")
        for mid, g in t.groupby("market_id", sort=False):
            self.all_ts[int(mid)] = g["ts_utc"].to_numpy(_NS).astype("int64")
            for ydir, h in g.groupby("yes_dir", sort=False):
                self.by[(int(mid), int(ydir))] = (h["ts_utc"].to_numpy(_NS).astype("int64"),
                                                  h["price_yes"].to_numpy(float), h["size_shares"].to_numpy(float))

    def first_taker_ts(self, market_id: int, t_from, t_to):
        """Timestamp (ns int) of the first taker fill of the market in [t_from, t_to), either direction; None."""
        ts = self.all_ts.get(int(market_id))
        if ts is None:
            return None
        a = np.searchsorted(ts, pd.Timestamp(t_from).value, side="left")
        if a < len(ts) and ts[a] < pd.Timestamp(t_to).value:
            return int(ts[a])
        return None

    def walk(self, market_id: int, side: str, t0, t1, max_price: float, stake_usd: float, participation: float,
             fee_coef: float = 0.0, net_of_fee: bool = False, min_price: float = 0.0, after_ns: int | None = None) -> dict:
        """Walk the taker fills of ``side`` ("yes" / "no") in [t0, t1) in time order.

        A fill is eligible when its side price p satisfies min_price <= p < max_price (with ``net_of_fee``:
        p + fee_coef * p * (1 - p) < max_price) and, if ``after_ns`` is given, its timestamp is later than that.
        Returns cost_usd, shares, fee_usd, n_fills (taken), n_window (all fills of that side in the window),
        flow_usd (notional of the eligible fills, before participation), first_fill_ns, last_fill_ns.
        """
        out = {"cost_usd": 0.0, "shares": 0.0, "fee_usd": 0.0, "n_fills": 0, "n_window": 0, "flow_usd": 0.0,
               "first_fill_ns": None, "last_fill_ns": None}
        rec = self.by.get((int(market_id), 1 if side == "yes" else -1))
        if rec is None:
            return out
        ts, py, sh = rec
        a = np.searchsorted(ts, pd.Timestamp(t0).value, side="left")
        b = np.searchsorted(ts, pd.Timestamp(t1).value, side="left")
        if b <= a:
            return out
        out["n_window"] = int(b - a)
        ts, py, sh = ts[a:b], py[a:b], sh[a:b]
        p = py if side == "yes" else 1.0 - py
        fee_ps = fee_coef * p * (1.0 - p)
        ok = (p >= min_price) & (p > 0) & (p < 1) & ((p + (fee_ps if net_of_fee else 0.0)) < max_price)
        if after_ns is not None:
            ok &= ts > after_ns
        if not ok.any():
            return out
        ts, p, sh, fee_ps = ts[ok], p[ok], sh[ok], fee_ps[ok]
        out["flow_usd"] = float((p * sh).sum())
        left = float(stake_usd)
        for i in range(len(p)):
            take = min(participation * sh[i], left / p[i])
            if take <= 0:
                break
            out["cost_usd"] += take * p[i]
            out["shares"] += take
            out["fee_usd"] += take * fee_ps[i]
            out["n_fills"] += 1
            if out["first_fill_ns"] is None:
                out["first_fill_ns"] = int(ts[i])
            out["last_fill_ns"] = int(ts[i])
            left -= take * p[i]
            if left <= 1e-9:
                break
        return out


_IDX: dict = {}


def tape_index(holdout_unlock=None) -> TapeIndex:
    """TapeIndex of the training tape (holdout fills only with the unlock phrase). Cached on the tape file."""
    st = data.PATHS["tape"].stat()
    key = (st.st_mtime_ns, st.st_size, data.holdout_unlocked(holdout_unlock))
    if key not in _IDX:
        _IDX.clear()
        _IDX[key] = TapeIndex(data.load_tape(taker_only=True, holdout_unlock=holdout_unlock))
    return _IDX[key]
