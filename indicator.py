# @name FVG15 1m Confirm
# XAUUSD: untouched 15m FVGs as key zones, 1m confirmation (2 of 3: engulfing, IFVG, structure).
# Paste this whole file into GecTerminal > Indicators > Developer Script, then Run & Apply.
# Rules: docs/strategy.md. Signals use closed 1m candles only (no repainting).
import bisect
import heapq
import math
import time

import numpy as np

VERSION = "1.0"

# Every rule choice that is not fixed by the strategy is a setting here (and in the chart's gear dialog).
DEFAULTS = {
    "min_zone": 0.0,      # minimum 15m FVG height in price (0 = off)
    "doji": 0.10,         # body <= doji x range: the candle is neither green nor red
    "sweep_tol": 0.0,     # a resweep must trade beyond the protected swing by more than this
    "expiry": 0,          # 1m candles after the touch before a setup dies (0 = never)
    "cisd_run": 2,        # candles in a same-colour run before its open becomes a CISD level
    "ifvg_back": 30,      # 1m candles before the touch an IFVG's gap may have formed
    "ifvg_min": 0.0,      # minimum 1m FVG height for IFVG
    "conf_window": 0,     # both confluences within this many 1m candles (0 = any time)
    "spread": 0.33,       # SL buffer beyond the protected swing; also the spread cost in results
    "slip": 0.10,         # slippage per market fill, used in results
    "rr": 2.0,            # TP1 in R
    "tp2_tf": 5,          # TP2 / break-even timeframe in minutes: 1, 5 or 15 (0 = off)
    "tp_look": 4320,      # 1m candles back to search for TP2 / BE levels (3 days)
    "use_be": True,       # results move the stop to break-even after the BE level is taken
}

BUY, SELL = 1, -1


# ----------------------------------------------------------------------------- candle helpers
def colours(o, h, l, c, doji):
    """green / red boolean arrays; a doji (tiny body) is neither."""
    rng = h - l
    body = np.abs(c - o)
    is_doji = (rng <= 0) | (body <= doji * rng)
    return (c > o) & ~is_doji, (c < o) & ~is_doji


def build_htf(t, o, h, l, c, n, secs):
    """Higher-timeframe candles from the first n 1m bars.

    Returns a dict of arrays for COMPLETE candles only:
      first/last = 1m indexes, avail = 1m index at whose close the candle is known complete,
      start = bucket start time. The first bucket is dropped if the data starts mid-bucket.
    """
    if n == 0:
        return None
    tt = t[:n]
    b = tt // secs
    starts = np.flatnonzero(np.r_[True, b[1:] != b[:-1]])
    ends = np.r_[starts[1:] - 1, n - 1]
    full_end = tt[ends] + 60 >= (b[ends] + 1) * secs          # last minute of the bucket is present
    avail = np.where(full_end, ends, ends + 1)
    keep = np.ones(starts.size, dtype=bool)
    if tt[starts[0]] % secs != 0:
        keep[0] = False                                          # partial first bucket
    keep &= avail < n                                            # completion not yet known
    if not keep.any():
        return None
    s, e = starts[keep], ends[keep]
    return {
        "first": s, "last": e, "avail": avail[keep], "start": b[s] * secs,
        "o": o[:n][s], "c": c[:n][e],
        "h": np.maximum.reduceat(h[:n], starts)[keep],
        "l": np.minimum.reduceat(l[:n], starts)[keep],
    }


def find_fvgs(hc, min_size):
    """15m FVGs from complete candles: list of (k, dir, bottom, top)."""
    out = []
    H, L = hc["h"], hc["l"]
    for k in range(2, H.size):
        if L[k] > H[k - 2] and L[k] - H[k - 2] >= min_size:
            out.append((k, BUY, float(H[k - 2]), float(L[k])))
        elif H[k] < L[k - 2] and L[k - 2] - H[k] >= min_size:
            out.append((k, SELL, float(H[k]), float(L[k - 2])))
    return out


def parse_manual(text):
    """'4012.5-4018.2B; 3990-3995S' -> [(dir, bottom, top)]. B = bullish (buy) zone, S = bearish (sell)."""
    out = []
    for part in (text or "").replace(",", ";").split(";"):
        p = part.strip().upper()
        if len(p) < 4 or p[-1] not in "BS":
            continue
        try:
            a, b = p[:-1].split("-")
            lo, hi = sorted((float(a), float(b)))
        except ValueError:
            continue
        if hi > lo:
            out.append((BUY if p[-1] == "B" else SELL, lo, hi))
    return out


# ----------------------------------------------------------------------------- 1m confluence arrays
def structure(o, h, l, c, green, red, n, run_min):
    """MSS and CISD events per bar for both directions (closed candles only).

    MSS buy : close above the latest confirmed swing high (green->red pair) not yet closed above.
    CISD buy: green candle closes above the open of the latest run of >= run_min consecutive red candles.
    Sells mirror this.
    """
    mss_b = [False] * n
    mss_s = [False] * n
    cisd_b = [False] * n
    cisd_s = [False] * n
    sh = sl = None
    rlen = glen = 0
    rstart = gstart = 0
    cb = cs = None
    for i in range(n):
        ci = c[i]
        if sh is not None and ci > sh:
            mss_b[i] = True
            sh = None
        if sl is not None and ci < sl:
            mss_s[i] = True
            sl = None
        if cb is not None and green[i] and ci > cb:
            cisd_b[i] = True
            cb = None
        if cs is not None and red[i] and ci < cs:
            cisd_s[i] = True
            cs = None
        if red[i]:
            rlen += 1
            if rlen == 1:
                rstart = i
            if rlen >= run_min:
                cb = o[rstart]
        else:
            rlen = 0
        if green[i]:
            glen += 1
            if glen == 1:
                gstart = i
            if glen >= run_min:
                cs = o[gstart]
        else:
            glen = 0
        if i > 0 and green[i - 1] and red[i]:
            sh = max(h[i - 1], h[i])
        if i > 0 and red[i - 1] and green[i]:
            sl = min(l[i - 1], l[i])
    return mss_b, mss_s, cisd_b, cisd_s


def ifvg_events(h, l, c, n, min_size):
    """For each bar j: formation indexes k of 1m FVGs that close j inverts for the first time.

    buy : bearish FVG (high[k] < low[k-2]) and close[j] > low[k-2]
    sell: bullish FVG (low[k] > high[k-2]) and close[j] < high[k-2]
    """
    ev_b = [None] * n
    ev_s = [None] * n
    bear, bull = [], []
    for j in range(n):
        cj = c[j]
        while bear and bear[0][0] < cj:
            k = heapq.heappop(bear)[1]
            ev_b[j] = (ev_b[j] or []) + [k]
        while bull and -bull[0][0] > cj:
            k = heapq.heappop(bull)[1]
            ev_s[j] = (ev_s[j] or []) + [k]
        if j >= 2:
            if h[j] < l[j - 2] and l[j - 2] - h[j] >= min_size:
                heapq.heappush(bear, (l[j - 2], j))
            elif l[j] > h[j - 2] and l[j] - h[j - 2] >= min_size:
                heapq.heappush(bull, (-h[j - 2], j))
    return ev_b, ev_s


# ----------------------------------------------------------------------------- zones and setups
class Zone:
    __slots__ = ("id", "dir", "bot", "top", "start", "born", "manual", "state", "why", "touch", "swing",
                 "sc", "conf", "str_kind", "wait", "end", "signal")

    def __init__(self, zid, d, bot, top, start, born, manual=False):
        self.id, self.dir, self.bot, self.top = zid, d, bot, top
        self.start, self.born, self.manual = start, born, manual
        self.state = "untouched"      # untouched -> active -> signal | dead | merged
        self.why = None
        self.touch = self.swing = self.sc = self.wait = self.end = self.signal = None
        self.conf = {}
        self.str_kind = ""


def _targets(d, entry, tp1, j, tfc, H, L, C, look):
    """TP2 = nearest untaken ITL level beyond TP1; BE = nearest untaken weak high/low between entry and TP1."""
    if tfc is None:
        return None, None
    kend = bisect.bisect_right(tfc["avail_l"], j)
    w0 = max(0, j - look + 1)
    kstart = bisect.bisect_left(tfc["first_l"], w0)
    if kend - kstart < 2:
        return None, None
    if d > 0:
        suf = np.maximum.accumulate(H[w0:j + 1][::-1])[::-1]
    else:
        suf = np.minimum.accumulate(L[w0:j + 1][::-1])[::-1]

    def untaken(level, a):
        if a > j:
            return True
        return suf[a - w0] < level if d > 0 else suf[a - w0] > level

    th, tl, g, r, last = tfc["h"], tfc["l"], tfc["g"], tfc["r"], tfc["last"]
    levels, weak = [], []
    for k in range(kstart + 1, kend):
        a = int(last[k]) + 1
        if d > 0:
            if g[k - 1] and r[k]:                                  # weak high
                lv = max(th[k - 1], th[k])
                if lv > entry and untaken(lv, a):
                    levels.append(lv)
                    weak.append(lv)
            if k - 2 >= kstart and th[k] < tl[k - 2]:              # bearish FVG, near edge = bottom
                if th[k] > entry and untaken(th[k], a):
                    levels.append(th[k])
                for m in range(k - 2, max(kstart, k - 5) - 1, -1):  # bearish OB: last green before the drop
                    if g[m]:
                        if tl[m] > entry and untaken(tl[m], a):
                            levels.append(tl[m])
                        break
            if k - 2 >= kstart and tl[k] > th[k - 2]:              # bullish FVG closed below -> bearish IFVG
                bot = th[k - 2]
                if bot > entry and a <= j:
                    hit = np.flatnonzero(C[a:j + 1] < bot)
                    if hit.size and untaken(bot, a + int(hit[0]) + 1):
                        levels.append(bot)
        else:
            if r[k - 1] and g[k]:                                  # weak low
                lv = min(tl[k - 1], tl[k])
                if lv < entry and untaken(lv, a):
                    levels.append(lv)
                    weak.append(lv)
            if k - 2 >= kstart and tl[k] > th[k - 2]:              # bullish FVG, near edge = top
                if tl[k] < entry and untaken(tl[k], a):
                    levels.append(tl[k])
                for m in range(k - 2, max(kstart, k - 5) - 1, -1):  # bullish OB: last red before the rally
                    if r[m]:
                        if th[m] < entry and untaken(th[m], a):
                            levels.append(th[m])
                        break
            if k - 2 >= kstart and th[k] < tl[k - 2]:              # bearish FVG closed above -> bullish IFVG
                top = tl[k - 2]
                if top < entry and a <= j:
                    hit = np.flatnonzero(C[a:j + 1] > top)
                    if hit.size and untaken(top, a + int(hit[0]) + 1):
                        levels.append(top)
    if d > 0:
        beyond = [x for x in levels if x > tp1]
        inside = [x for x in weak if entry < x < tp1]
        return (float(min(beyond)) if beyond else None), (float(min(inside)) if inside else None)
    beyond = [x for x in levels if x < tp1]
    inside = [x for x in weak if tp1 < x < entry]
    return (float(max(beyond)) if beyond else None), (float(max(inside)) if inside else None)


def simulate(sig, H, L, n, spread, slip, use_be):
    """Outcome of one signal on bars after it. SL is assumed first when one candle reaches SL and TP.

    Prices are bid (chart) prices. Buy fills at ask (+spread) plus slippage; a sell's stop and target
    trigger on the ask (bid + spread). Returns (result, exit_bar, R, be_bar); result in tp, sl, be, open.
    """
    d, i, entry, risk = sig["dir"], sig["bar"], sig["entry"], sig["risk"]
    stop, tp = sig["sl"], sig["tp1"]
    be = sig["be"] if use_be else None
    be_bar = None
    if d > 0:
        fill = entry + spread + slip
        for m in range(i + 1, n):
            if L[m] <= stop:
                return ("be" if be_bar is not None else "sl"), m, (stop - slip - fill) / risk, be_bar
            if H[m] >= tp:
                return "tp", m, (tp - fill) / risk, be_bar
            if be is not None and be_bar is None and H[m] > be:
                be_bar, stop = m, max(stop, fill)
    else:
        fill = entry - slip
        for m in range(i + 1, n):
            if H[m] + spread >= stop:
                return ("be" if be_bar is not None else "sl"), m, (fill - stop - slip) / risk, be_bar
            if L[m] + spread <= tp:
                return "tp", m, (fill - tp) / risk, be_bar
            if be is not None and be_bar is None and L[m] < be:
                be_bar, stop = m, min(stop, fill)
    return "open", None, None, be_bar


def run_engine(t, o, h, l, c, n, cfg=None, manual=()):
    """Run the strategy over the first n (closed) 1m bars. Everything decided at bar i uses bars <= i."""
    cfg = dict(DEFAULTS, **(cfg or {}))
    t = np.asarray(t, dtype=np.int64)
    o, h, l, c = (np.asarray(a, dtype=float) for a in (o, h, l, c))
    n = int(min(n, t.size))
    res = {"zones": [], "signals": [], "events": [], "kills": {}, "cfg": cfg, "n": n}
    if n < 3:
        return res
    green, red = colours(o[:n], h[:n], l[:n], c[:n], cfg["doji"])
    O, H, L, C = o[:n].tolist(), h[:n].tolist(), l[:n].tolist(), c[:n].tolist()
    G, R = green.tolist(), red.tolist()
    eng_b = (green[1:] & red[:-1] & (o[1:n] <= c[:n - 1]) & (c[1:n] >= o[:n - 1])).tolist()
    eng_s = (red[1:] & green[:-1] & (o[1:n] >= c[:n - 1]) & (c[1:n] <= o[:n - 1])).tolist()
    eng_b, eng_s = [False] + eng_b, [False] + eng_s
    mss_b, mss_s, cisd_b, cisd_s = structure(O, H, L, C, G, R, n, max(1, int(cfg["cisd_run"])))
    ifv_b, ifv_s = ifvg_events(H, L, C, n, float(cfg["ifvg_min"]))

    tf = int(cfg["tp2_tf"])
    tfc = build_htf(t, o, h, l, c, n, tf * 60) if tf in (1, 5, 15) else None
    if tfc is not None:
        tg, tr = colours(tfc["o"], tfc["h"], tfc["l"], tfc["c"], cfg["doji"])
        tfc.update(g=tg.tolist(), r=tr.tolist(), avail_l=tfc["avail"].tolist(), first_l=tfc["first"].tolist())
        tfc["h"], tfc["l"] = tfc["h"].tolist(), tfc["l"].tolist()
    Hn, Ln, Cn = h[:n], l[:n], c[:n]

    zones = res["zones"]
    sched = {}
    for d, lo, hi in manual:
        sched.setdefault(0, []).append((d, lo, hi, int(t[0]), True))
    h15 = build_htf(t, o, h, l, c, n, 900)
    if h15 is not None:
        for k, d, lo, hi in find_fvgs(h15, float(cfg["min_zone"])):
            born = int(h15["last"][k]) + 1
            sched.setdefault(born, []).append((d, lo, hi, int(h15["start"][k - 1]), False))

    bull, bear, active = [], [], []           # bull: sorted (top, id); bear: sorted (-bottom, id)
    events, kills = res["events"], res["kills"]
    tol, back, win, exp = float(cfg["sweep_tol"]), int(cfg["ifvg_back"]), int(cfg["conf_window"]), int(cfg["expiry"])
    rr, buf = float(cfg["rr"]), float(cfg["spread"])

    def add_zone(d, lo, hi, start, i, manual_flag):
        if d > 0:
            idx = bisect.bisect_left(bull, (lo, -1))
            hit = [p for p in bull[idx:] if zones[p[1]].bot <= hi]
            src = bull
        else:
            idx = bisect.bisect_left(bear, (-hi, -1))
            hit = [p for p in bear[idx:] if zones[p[1]].top >= lo]
            src = bear
        for p in hit:                                           # overlapping untouched zones merge into one
            z = zones[p[1]]
            lo, hi, start = min(lo, z.bot), max(hi, z.top), min(start, z.start)
            manual_flag = manual_flag or z.manual
            z.state, z.end = "merged", i
            src.remove(p)
        z = Zone(len(zones), d, lo, hi, start, i, manual_flag)
        zones.append(z)
        if d > 0:
            bisect.insort(bull, (hi, z.id))
        else:
            bisect.insort(bear, (-lo, z.id))

    for i in range(n + 1):
        for d, lo, hi, start, man in sched.get(i, ()):
            add_zone(d, lo, hi, start, i, man)
        if i == n:
            break
        li, hi_, ci = L[i], H[i], C[i]
        while bull and bull[-1][0] >= li:
            z = zones[bull.pop()[1]]
            z.state, z.touch = "active", i
            active.append(z)
            events.append((i, "touch", z.dir, z.id))
        while bear and -bear[-1][0] <= hi_:
            z = zones[bear.pop()[1]]
            z.state, z.touch = "active", i
            active.append(z)
            events.append((i, "touch", z.dir, z.id))
        if not active:
            continue
        keep, fire = [], []
        for z in active:
            d, dead = z.dir, None
            if z.swing is None:
                if (ci < z.bot) if d > 0 else (ci > z.top):
                    dead = "close"
                elif i >= 1 and ((R[i - 1] and G[i]) if d > 0 else (G[i - 1] and R[i])):
                    lv = min(L[i - 1], li) if d > 0 else max(H[i - 1], hi_)
                    if (lv > z.top) if d > 0 else (lv < z.bot):
                        dead = "swing_out"
                    else:
                        z.swing, z.sc = lv, i
                        events.append((i, "swing", d, z.id))
            else:
                if (li < z.swing - tol) if d > 0 else (hi_ > z.swing + tol):
                    dead = "resweep"
                elif (ci < z.bot) if d > 0 else (ci > z.top):
                    dead = "close"
            if dead is None:
                if eng_b[i] if d > 0 else eng_s[i]:
                    z.conf["ENG"] = i
                    events.append((i, "ENG", d, z.id))
                evs = ifv_b[i] if d > 0 else ifv_s[i]
                if evs and max(evs) >= z.touch - back:
                    z.conf["IFVG"] = i
                    events.append((i, "IFVG", d, z.id))
                ms, cs = (mss_b[i], cisd_b[i]) if d > 0 else (mss_s[i], cisd_s[i])
                if ms or cs:
                    z.conf["STR"] = i
                    z.str_kind = "MSS" if ms else "CISD"
                    events.append((i, z.str_kind, d, z.id))
                live = [k for k, b in z.conf.items() if win <= 0 or b > i - win]
                if z.swing is not None and len(live) >= 2:
                    fire.append(z)
                    continue
                if live and z.wait is None:
                    z.wait = i
                    events.append((i, "wait", d, z.id))
                if exp > 0 and i - z.touch >= exp:
                    dead = "expiry"
            if dead is not None:
                z.state, z.why, z.end = "dead", dead, i
                kills[dead] = kills.get(dead, 0) + 1
                events.append((i, "kill:" + dead, d, z.id))
            else:
                keep.append(z)
        for d in (BUY, SELL):
            cand = [z for z in fire if z.dir == d]
            if not cand:
                continue
            cand.sort(key=lambda z: (z.touch, z.id))
            z = cand[0]
            for other in cand[1:]:                               # same candle, same side: one signal
                other.state, other.why, other.end = "dead", "dup", i
                kills["dup"] = kills.get("dup", 0) + 1
            entry, sw = ci, z.swing
            sl = sw - buf if d > 0 else sw + buf
            risk = entry - sl if d > 0 else sl - entry
            tp1 = entry + d * rr * risk
            tp2, be = _targets(d, entry, tp1, i, tfc, Hn, Ln, Cn, int(cfg["tp_look"]))
            types = sorted(k for k, b in z.conf.items() if win <= 0 or b > i - win)
            names = [z.str_kind if k == "STR" else k for k in types]
            sig = {"dir": d, "bar": i, "time": int(t[i]), "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2,
                   "be": be, "swing": sw, "sc": z.sc, "risk": risk, "zone": z.id, "types": types,
                   "conf": "+".join(names)}
            z.state, z.end, z.signal = "signal", i, len(res["signals"])
            res["signals"].append(sig)
            events.append((i, "signal", d, z.id))
        active = keep
    for sig in res["signals"]:
        r_, m, rv, be_bar = simulate(sig, H, L, n, float(cfg["spread"]), float(cfg["slip"]), bool(cfg["use_be"]))
        sig.update(result=r_, exit=m, R=rv, be_bar=be_bar)
        if be_bar is not None:
            events.append((be_bar, "be", sig["dir"], sig["zone"]))
    events.sort(key=lambda e: e[0])
    return res


# ----------------------------------------------------------------------------- chart output
def _fmt(p):
    return ("%.2f" % p) if p is not None else "-"


def _when(ts):
    return time.strftime("%m-%d %H:%M", time.gmtime(int(ts)))


def closed_count(t, mode):
    """How many bars are closed: the last bar is the forming one while its minute has not ended."""
    n = int(t.size)
    if n == 0:
        return 0
    if mode == "yes":
        return n - 1
    if mode == "no":
        return n
    return n - 1 if time.time() < float(t[-1]) + 60 else n


def render(res, t, c, n_all, cfg, show):
    zones, sigs = res["zones"], res["signals"]
    n = res["n"]
    last_t = int(t[n_all - 1]) if n_all else 0
    boxes, segs, marks, labels = [], [], [], []
    col_b, col_s = "#22c55e", "#ef4444"
    price = float(c[n - 1]) if n else 0.0

    live = [z for z in zones if z.state in ("untouched", "active")]
    live.sort(key=lambda z: (z.state != "active", min(abs(price - z.bot), abs(price - z.top))))
    for z in live[:200]:
        act = z.state == "active"
        lab = ("Manual " if z.manual else "15m FVG ") + ("BUY" if z.dir > 0 else "SELL") + (" active" if act else "")
        boxes.append({"time1": z.start, "time2": last_t, "price1": z.top, "price2": z.bot,
                      "fillColor": col_b if z.dir > 0 else col_s, "opacity": 0.28 if act else 0.12,
                      "borderColor": col_b if z.dir > 0 else col_s, "borderWidth": 1,
                      "label": lab[:24], "extendRight": True})
        if z.swing is not None and act:
            segs.append({"time1": int(t[z.sc - 1]), "time2": last_t, "price1": z.swing, "price2": z.swing,
                         "color": "#f59e0b", "width": 2, "style": "dashed", "label": "Protected swing"})
    if show["dead"]:
        done = [z for z in zones if z.state in ("dead", "signal") and z.touch is not None]
        for z in done[-80:]:
            lab = ("signal" if z.state == "signal" else "dead: " + str(z.why))
            boxes.append({"time1": z.start, "time2": int(t[z.end]), "price1": z.top, "price2": z.bot,
                          "fillColor": "#94a3b8", "opacity": 0.08, "borderWidth": 0, "label": lab[:24],
                          "extendRight": False})

    for s in sigs[-60:]:
        d = s["dir"]
        t1 = int(t[s["bar"]])
        t2 = int(t[s["exit"]]) if s["exit"] is not None else last_t
        ext = "right" if s["exit"] is None else "none"
        segs.append({"time1": int(t[s["sc"] - 1]), "time2": t1, "price1": s["swing"], "price2": s["swing"],
                     "color": "#f59e0b", "width": 2, "style": "dashed", "label": "Protected swing"})
        for name, p, colr in (("Entry", s["entry"], "#e2e8f0"), ("SL", s["sl"], "#f43f5e"),
                              ("TP1 %gR" % cfg["rr"], s["tp1"], "#10b981"), ("TP2", s["tp2"], "#22d3ee")):
            if p is None:
                continue
            segs.append({"time1": t1, "time2": t2, "price1": p, "price2": p, "color": colr, "width": 2,
                         "extend": ext, "label": ("%s %s" % (name, _fmt(p)))[:24]})
        if s["be"] is not None:
            segs.append({"time1": t1, "time2": t2, "price1": s["be"], "price2": s["be"], "color": "#a78bfa",
                         "width": 1, "style": "dotted", "extend": ext, "label": ("BE at " + _fmt(s["be"]))[:24]})
        marks.append({"time": t1, "position": "belowBar" if d > 0 else "aboveBar",
                      "shape": "arrowUp" if d > 0 else "arrowDown", "color": col_b if d > 0 else col_s,
                      "text": "BUY" if d > 0 else "SELL"})
        labels.append({"time": t1, "price": s["entry"], "text": ("%s %s" % ("BUY" if d > 0 else "SELL", s["conf"]))[:24],
                       "color": "#0f172a", "bg": col_b if d > 0 else col_s})
        if s["exit"] is not None:
            marks.append({"time": t2, "position": "aboveBar" if d > 0 else "belowBar", "shape": "circle",
                          "color": "#10b981" if s["result"] == "tp" else "#94a3b8" if s["result"] == "be" else "#f43f5e",
                          "text": s["result"].upper()})
    if show["conf"]:
        seen = set()
        for (i, kind, d, zid) in res["events"]:
            if kind in ("ENG", "IFVG", "MSS", "CISD") and (i, kind, d) not in seen and i < n:
                seen.add((i, kind, d))
                marks.append({"time": int(t[i]), "position": "belowBar" if d > 0 else "aboveBar", "shape": "circle",
                              "color": "#f59e0b", "text": kind})
    marks.sort(key=lambda m: m["time"])
    return boxes[:300], segs[-300:], marks[-600:], labels[-300:]


def summary(sigs):
    done = [s for s in sigs if s["result"] != "open"]
    wins = sum(1 for s in done if s["result"] == "tp")
    loss = sum(1 for s in done if s["result"] == "sl")
    bes = sum(1 for s in done if s["result"] == "be")
    net = sum(s["R"] for s in done)
    return len(done), wins, loss, bes, net


def calculate(data, params, ctx):
    t0 = time.time()
    g1 = "Zones and setups"
    g2 = "Confluence"
    g3 = "Risk and targets"
    g4 = "Display and alerts"
    cfg = {
        "min_zone": input_float("min_zone", DEFAULTS["min_zone"], "Min 15m FVG size ($)", g1, min=0, step=0.1),
        "doji": input_float("doji", DEFAULTS["doji"], "Doji: body <= x range", g1, min=0, max=0.9, step=0.05),
        "sweep_tol": input_float("sweep_tol", DEFAULTS["sweep_tol"], "Resweep tolerance ($)", g1, min=0, step=0.01),
        "expiry": input_int("expiry", DEFAULTS["expiry"], "Expire after N 1m bars (0=never)", g1, min=0, max=5000),
        "cisd_run": input_int("cisd_run", DEFAULTS["cisd_run"], "CISD run length", g2, min=1, max=10),
        "ifvg_back": input_int("ifvg_back", DEFAULTS["ifvg_back"], "IFVG: bars before touch", g2, min=0, max=500),
        "ifvg_min": input_float("ifvg_min", DEFAULTS["ifvg_min"], "IFVG min size ($)", g2, min=0, step=0.05),
        "conf_window": input_int("conf_window", DEFAULTS["conf_window"], "Confluences within N bars (0=any)", g2, min=0, max=500),
        "spread": input_float("spread", DEFAULTS["spread"], "SL buffer / spread ($)", g3, min=0, step=0.01),
        "slip": input_float("slip", DEFAULTS["slip"], "Slippage in results ($)", g3, min=0, step=0.01),
        "rr": input_float("rr", DEFAULTS["rr"], "TP1 (R)", g3, min=0.5, max=10, step=0.5),
        "tp2_tf": input_select("tp2_tf", 5, [5, 1, 15, 0], "TP2 / BE timeframe (min, 0=off)", g3),
        "tp_look": DEFAULTS["tp_look"],
        "use_be": input_bool("use_be", True, "Results: move SL to BE", g3),
    }
    show = {
        "dead": input_bool("show_dead", True, "Show used / dead zones", g4),
        "conf": input_bool("show_conf", True, "Show confluence markers", g4),
    }
    alerts_on = input_bool("alerts", True, "Send alerts", g4)
    forming = input_select("forming", "auto", ["auto", "yes", "no"], "Last bar is forming", g4)
    manual = parse_manual(input_text("manual", "", "Manual zones: 4010-4015B;4060-4066S", g4))

    t = data.time
    n_all = len(data)
    rows = []
    if n_all < 3:
        return {"dashboard": {"title": "FVG15 1m Confirm", "rows": [{"label": "Bars", "value": str(n_all)}]}}
    step = int(np.median(np.diff(t[-min(n_all, 300):]))) if n_all > 1 else 0
    tf_name = str(getattr(ctx, "timeframe", "") or "")
    if step != 60:
        rows.append({"label": "WARNING", "value": "Switch chart to 1m", "color": "#f43f5e"})
        rows.append({"label": "Chart timeframe", "value": (tf_name or ("%ds" % step))[:24]})
        return {"dashboard": {"title": "FVG15 1m Confirm", "position": "topRight", "rows": rows}}

    n = closed_count(t, forming)
    res = run_engine(t, data.open, data.high, data.low, data.close, n, cfg, manual)
    boxes, segs, marks, labels = render(res, t, data.close, n_all, cfg, show)

    zones, sigs = res["zones"], res["signals"]
    unt_b = sum(1 for z in zones if z.state == "untouched" and z.dir > 0)
    unt_s = sum(1 for z in zones if z.state == "untouched" and z.dir < 0)
    act = [z for z in zones if z.state == "active"]
    hours = (float(t[-1]) - float(t[0])) / 3600.0
    rows.append({"label": "Bars loaded", "value": "%d (%.0fh)" % (n_all, hours)})
    rows.append({"label": "History from", "value": _when(t[0]) + " UTC"})
    rows.append({"label": "Zones untouched", "value": "BUY %d / SELL %d" % (unt_b, unt_s)})
    if act:
        z = max(act, key=lambda z: z.touch)
        side = "BUY" if z.dir > 0 else "SELL"
        k = len(z.conf)
        state = ("%s swing %s" % (side, _fmt(z.swing))) if z.swing is not None else ("%s wait swing" % side)
        rows.append({"label": "Setup", "value": state[:24], "color": "#f59e0b"})
        names = [z.str_kind if x == "STR" else x for x in sorted(z.conf)]
        rows.append({"label": "Confluence", "value": ("%d/3 %s" % (k, "+".join(names)))[:24]})
        rows.append({"label": "Active setups", "value": str(len(act))})
    else:
        rows.append({"label": "Setup", "value": "waiting for a touch"})
    if sigs:
        s = sigs[-1]
        rows.append({"label": "Last signal", "value": ("%s %s" % ("BUY" if s["dir"] > 0 else "SELL", _when(s["time"])))[:24],
                     "color": "#22c55e" if s["dir"] > 0 else "#ef4444"})
        rows.append({"label": "Entry / SL", "value": "%s / %s" % (_fmt(s["entry"]), _fmt(s["sl"]))})
        rows.append({"label": "TP1 / TP2", "value": "%s / %s" % (_fmt(s["tp1"]), _fmt(s["tp2"]))})
        rows.append({"label": "Last result", "value": (s["result"] + ((" %+.2fR" % s["R"]) if s["R"] is not None else ""))[:24]})
    k_done, wins, loss, bes, net = summary(sigs)
    rows.append({"label": "Trades (loaded bars)", "value": "%d: %dW %dL %dBE" % (k_done, wins, loss, bes)})
    rows.append({"label": "Net R (after costs)", "value": "%+.2fR" % net})
    kl = res["kills"]
    rows.append({"label": "Killed: resweep", "value": str(kl.get("resweep", 0))})
    rows.append({"label": "Killed: close/other", "value": "%d / %d" % (kl.get("close", 0), kl.get("swing_out", 0) + kl.get("expiry", 0))})
    rows.append({"label": "Older zones", "value": "add in Manual zones"})
    rows.append({"label": "Run time", "value": "%.2fs v%s" % (time.time() - t0, VERSION)})

    if alerts_on and n >= 1:
        last = n - 1
        sent = set()
        for (i, kind, d, zid) in res["events"]:
            if i != last or kind not in ("wait", "signal", "be"):
                continue
            side = "BUY" if d > 0 else "SELL"
            key = (kind, d)
            if key in sent:
                continue
            sent.add(key)
            if kind == "wait":
                z = zones[zid]
                names = [z.str_kind if x == "STR" else x for x in sorted(z.conf)]
                ctx.emit_alert(side=side, stage="WAIT " + side, entry=float(data.close[last]), bar_time=int(t[last]),
                               note="Waiting for confirmation on %s Setup. Zone %s-%s, 1/3: %s" % (
                                   "Buy" if d > 0 else "Sell", _fmt(z.bot), _fmt(z.top), "+".join(names)))
            elif kind == "signal":
                s = next(s for s in sigs if s["bar"] == i and s["dir"] == d)
                ctx.emit_alert(side=side, stage=side + " NOW", entry=s["entry"], sl=s["sl"], tp=s["tp1"],
                               bar_time=int(t[last]),
                               note="%s NOW. %s. Entry %s SL %s TP1 %s (%gR) TP2 %s" % (
                                   side, s["conf"], _fmt(s["entry"]), _fmt(s["sl"]), _fmt(s["tp1"]), cfg["rr"],
                                   _fmt(s["tp2"]) if s["tp2"] is not None else "none"))
            else:
                s = next((s for s in sigs if s["be_bar"] == i and s["dir"] == d), None)
                if s is not None:
                    ctx.emit_alert(side=side, stage="SET BE", entry=s["entry"], sl=s["entry"], tp=s["tp1"],
                                   bar_time=int(t[last]),
                                   note="Set BE: %s level %s taken. Move SL to entry %s. TP1 stays %s" % (
                                       "weak high" if d > 0 else "weak low", _fmt(s["be"]), _fmt(s["entry"]), _fmt(s["tp1"])))

    return {"boxes": boxes, "segments": segs, "markers": marks, "labels": labels,
            "dashboard": {"title": "FVG15 1m Confirm", "position": "topRight", "rows": rows[:20]}}
