"""A local stand-in for GecTerminal's Python sandbox (Developer Script), written from its documented limits.

It runs indicator.py the way the site does: source text exec'd in a fresh namespace with only the allowed
imports, input_*/style_* helpers injected as globals, calculate(data, params, ctx) called, then the output
and alerts are checked against the site's caps.
"""
import builtins
import json
import math
import re
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {"numpy", "math", "cmath", "statistics", "itertools", "functools", "collections", "dataclasses",
           "typing", "enum", "bisect", "heapq", "operator", "random", "datetime", "time", "_strptime",
           "decimal", "fractions", "re", "json", "warnings"}
STAGE = re.compile(r"^[A-Za-z0-9_ .-]{1,32}$")
TIME_LIMIT = 3.0


def _import(name, globals=None, locals=None, fromlist=(), level=0):
    if level == 0 and name.split(".")[0] not in ALLOWED:
        raise ImportError("'%s' is not available in the indicator sandbox" % name)
    return builtins.__import__(name, globals, locals, fromlist, level)


class Candles:
    def __init__(self, t, o, h, l, c):
        self.time = np.asarray(t, dtype=np.int64)
        self.open, self.high, self.low, self.close = (np.asarray(a, dtype=float) for a in (o, h, l, c))
        self.volume = np.zeros(self.time.size)

    def __len__(self):
        return int(self.time.size)

    def __getitem__(self, key):
        return getattr(self, key)


class Context:
    def __init__(self, symbol="XAUUSD", timeframe="1m"):
        self.symbol, self.timeframe, self.styles = symbol, timeframe, {}
        self.alerts = []

    def emit_alert(self, payload=None, **fields):
        a = dict(payload or {}, **fields)
        if "bar_time" in a:
            a["barTime"] = a.pop("bar_time")
        if len(self.alerts) < 20:
            self.alerts.append(a)


def _helpers(params, schema):
    def make(kind):
        def f(key, default=None, label=None, group=None, *args, **kw):
            if kind == "select":
                options = args[0] if args else kw.get("options")
                label = label if not args else (args[1] if len(args) > 1 else kw.get("label"))
                schema[key] = (kind, default, options)
                v = params.get(key, default)
                return v if v in options else default
            schema[key] = (kind, default, label)
            v = params.get(key, default)
            if kind == "text":
                return str(v)[:200]
            if kind == "int":
                return int(v)
            if kind == "float":
                return float(v)
            if kind == "bool":
                return bool(v)
            return v
        return f

    def select(key, default, options, label=None, group=None):
        schema[key] = ("select", default, options)
        v = params.get(key, default)
        return v if v in options else default

    def style(key, label=None, color="#6366f1", **kw):
        return {"color": color}

    return {"input_int": make("int"), "input_float": make("float"), "input_bool": make("bool"),
            "input_text": make("text"), "input_color": make("color"), "input_select": select,
            "style_line": style, "style_box": style, "style_color": style, "styles": {}}


def run_script(t, o, h, l, c, params=None, timeframe="1m", now=None, path=ROOT / "indicator.py"):
    """Run the indicator source like the site does. `now` fixes time.time() for repeatable tests."""
    src = Path(path).read_text(encoding="utf-8")
    safe = dict(builtins.__dict__)
    safe["__import__"] = _import
    safe["print"] = lambda *a, **k: None
    for name in ("input", "breakpoint", "exit", "quit", "help"):
        safe.pop(name, None)
    ns = {"__name__": "indicator", "__builtins__": safe, "np": np, "numpy": np, "math": math}
    schema = {}
    ns.update(_helpers(params or {}, schema))
    exec(compile(src, "indicator.py", "exec"), ns)
    if now is not None:
        ns["time"] = _FrozenTime(now)
    data = Candles(t, o, h, l, c)
    ctx = Context(timeframe=timeframe)
    t0 = time.perf_counter()
    out = ns["calculate"](data, dict(params or {}), ctx)
    elapsed = time.perf_counter() - t0
    check_output(out, ctx.alerts, data)
    return out, ctx.alerts, elapsed


class _FrozenTime:
    """time module stand-in whose clock is fixed (so 'is the last bar forming?' is repeatable)."""
    def __init__(self, now):
        import time as real
        self._real, self._now = real, float(now)

    def time(self):
        return self._now

    def __getattr__(self, name):
        return getattr(self._real, name)


def check_output(out, alerts, data):
    assert isinstance(out, dict), "calculate() must return a dict"
    json.dumps(out, default=_np_default, allow_nan=False)
    lines = [x for x in out.get("lines", []) if "data" in x]
    assert len(lines) <= 12
    assert len(out.get("boxes", [])) <= 300
    assert len(out.get("segments", [])) <= 300
    assert len(out.get("labels", [])) <= 300
    assert len(out.get("markers", [])) <= 600
    for b in out.get("boxes", []):
        for k in ("time1", "time2", "price1", "price2"):
            assert _finite(b[k]), (k, b)
        assert len(b.get("label", "")) <= 24
    for s in out.get("segments", []):
        for k in ("time1", "time2", "price1", "price2"):
            assert _finite(s[k]), (k, s)
        assert len(s.get("label", "")) <= 24
    for m in out.get("markers", []):
        assert _finite(m["time"]) and len(m.get("text", "")) <= 12, m
    for lb in out.get("labels", []):
        assert len(lb["text"]) <= 24, lb
    d = out.get("dashboard")
    if d:
        assert len(d.get("title", "")) <= 28
        assert len(d["rows"]) <= 20
        for r in d["rows"]:
            assert r["label"] and len(r["label"]) <= 24, r
            assert len(str(r["value"])) <= 24, r
    assert len(alerts) <= 20
    lo, hi = int(data.time[-2]), int(data.time[-1])
    for a in alerts:
        assert a["side"] in ("BUY", "SELL")
        assert STAGE.match(a["stage"]), a["stage"]
        assert len(a.get("note", "")) <= 280, a["note"]
        assert lo <= int(a["barTime"]) <= hi, "only the forming bar and the last closed bar may alert"
        for k in ("entry", "sl", "tp"):
            if k in a and a[k] is not None:
                assert _finite(a[k]) and a[k] > 0


def _finite(v):
    return isinstance(v, (int, float, np.integer, np.floating)) and math.isfinite(float(v))


def _np_default(v):
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return float(v)
    if isinstance(v, np.bool_):
        return bool(v)
    raise TypeError(type(v))
