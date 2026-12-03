"""indicator.py inside a GecTerminal-like sandbox: allowed imports only, output caps, text limits, speed."""
import numpy as np

from sandbox import run_script
from test_no_repaint import random_walk


def test_runs_on_2000_bars_within_limits():
    t, o, h, l, c = random_walk(2000, 5)
    out, alerts, secs = run_script(t, o, h, l, c, now=int(t[-1]) + 30)
    assert secs < 0.5, secs                    # site limit is 3 s in Pyodide; keep a wide margin
    assert out["dashboard"]["rows"]
    assert out["boxes"], "zones should be drawn"


def test_runs_on_30000_bars_within_limits():
    t, o, h, l, c = random_walk(30000, 6)
    out, alerts, secs = run_script(t, o, h, l, c, now=int(t[-1]) + 30)
    assert secs < 1.0, secs
    assert len(out["boxes"]) <= 300 and len(out["segments"]) <= 300 and len(out["markers"]) <= 600


def test_warns_when_chart_is_not_1m():
    t, o, h, l, c = random_walk(500, 8)
    t5 = t[0] + 300 * np.arange(t.size, dtype=np.int64)
    out, alerts, _ = run_script(t5, o, h, l, c, timeframe="5m")
    rows = out["dashboard"]["rows"]
    assert rows[0]["label"] == "WARNING" and "1m" in rows[0]["value"]
    assert alerts == []


def test_settings_change_behaviour_and_manual_zones():
    t, o, h, l, c = random_walk(1500, 9)
    p = float(c[-1])
    params = {"manual": "%.1f-%.1fB;%.1f-%.1fS" % (p - 80, p - 75, p + 75, p + 80), "tp2_tf": 0}
    out, _, _ = run_script(t, o, h, l, c, params, now=int(t[-1]) + 30)
    labels = [b["label"] for b in out["boxes"]]
    assert any(lb.startswith("Manual") for lb in labels)


def test_tiny_inputs_do_not_crash():
    for n in (1, 2, 3, 10):
        t, o, h, l, c = random_walk(max(n, 3), 1)
        run_script(t[:n] if n >= 2 else t[:2], o[:max(n, 2)], h[:max(n, 2)], l[:max(n, 2)], c[:max(n, 2)])
