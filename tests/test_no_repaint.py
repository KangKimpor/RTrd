"""No repainting: running on data cut at any bar must give the same past signals, events and alerts."""
from pathlib import Path

import numpy as np
import pytest

import indicator as ind
from candles import T0
from sandbox import run_script

DATA = Path(__file__).resolve().parents[1] / "backtest" / "data"


def random_walk(n, seed):
    """Gold-like 1m candles: random closes with trends and wicks, aligned to a 15m boundary."""
    rng = np.random.default_rng(seed)
    drift = np.repeat(rng.normal(0, 0.15, n // 120 + 1), 120)[:n]
    c = 4000 + np.cumsum(rng.normal(0, 0.8, n) + drift)
    o = np.r_[c[0], c[:-1]] + rng.normal(0, 0.05, n)
    h = np.maximum(o, c) + np.abs(rng.normal(0, 0.4, n))
    l = np.minimum(o, c) - np.abs(rng.normal(0, 0.4, n))
    t = T0 + 60 * np.arange(n, dtype=np.int64)
    return t, o, h, l, c


def comparable(res, upto):
    sig = [(s["dir"], s["bar"], s["entry"], s["sl"], s["tp1"], s["tp2"], s["be"], s["conf"])
           for s in res["signals"] if s["bar"] < upto]
    ev = [e for e in res["events"] if e[0] < upto]
    return sig, ev


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_engine_past_never_changes(seed):
    t, o, h, l, c = random_walk(2400, seed)
    full = ind.run_engine(t, o, h, l, c, len(t))
    assert full["signals"], "the walk should produce some signals"
    for k in list(range(100, len(t), 13)) + [s["bar"] + 1 for s in full["signals"]]:
        part = ind.run_engine(t[:k], o[:k], h[:k], l[:k], c[:k], k)
        assert comparable(part, k) == comparable(full, k), "repaint at cut %d" % k


def test_forming_bar_is_ignored():
    t, o, h, l, c = random_walk(1500, 7)
    full = ind.run_engine(t, o, h, l, c, len(t))
    for k in (400, 800, 1200):
        h2, l2, c2 = h.copy(), l.copy(), c.copy()
        h2[k] += 50.0; l2[k] -= 50.0; c2[k] -= 30.0                     # wild forming bar
        part = ind.run_engine(t[:k + 1], o[:k + 1], h2[:k + 1], l2[:k + 1], c2[:k + 1], k)
        assert comparable(part, k) == comparable(full, k)


def test_alerts_match_events_on_last_closed_bar():
    t, o, h, l, c = random_walk(1800, 11)
    full = ind.run_engine(t, o, h, l, c, len(t))
    stage = {"wait": "WAIT", "signal": "NOW", "be": "SET BE"}
    bars = sorted({e[0] for e in full["events"] if e[1] in stage})[:25]
    assert bars
    for b in bars + [b + 1 for b in bars[:5]]:
        k = b + 2                                        # bar b closed, bar b+1 forming
        _, alerts, _ = run_script(t[:k], o[:k], h[:k], l[:k], c[:k], now=int(t[k - 1]) + 30)
        want = sorted({(("BUY" if e[2] > 0 else "SELL"), e[1]) for e in full["events"]
                       if e[0] == b and e[1] in stage})
        kind = lambda s: "be" if s == "SET BE" else "wait" if s.startswith("WAIT") else "signal"
        got = sorted({(a["side"], kind(a["stage"])) for a in alerts})
        assert got == want, (b, got, want)
        assert all(a["barTime"] == int(t[b]) for a in alerts)


@pytest.mark.skipif(not any(DATA.glob("XAUUSD_M1_*.csv")), reason="no downloaded market data")
def test_real_data_past_never_changes():
    f = sorted(DATA.glob("XAUUSD_M1_*.csv"))[-1]
    a = np.loadtxt(f, delimiter=",", skiprows=1)[:6000]
    t, o, h, l, c = a[:, 0].astype(np.int64), a[:, 1], a[:, 2], a[:, 3], a[:, 4]
    full = ind.run_engine(t, o, h, l, c, len(t))
    for k in list(range(500, len(t), 97)) + [s["bar"] + 1 for s in full["signals"]][:40]:
        part = ind.run_engine(t[:k], o[:k], h[:k], l[:k], c[:k], k)
        assert comparable(part, k) == comparable(full, k), "repaint at cut %d" % k
