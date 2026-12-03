"""Backtest of indicator.py on XAUUSD 1m data (same engine as the chart script).

  python backtest/fetch_histdata.py 2025-11 2026-11     # once: download bid 1m bars (UTC)
  python backtest/run_backtest.py                        # tune on the first 8 months, test once on the rest

Costs: spread (default 0.33) + slippage (0.10) per market fill. A candle that reaches both SL and TP
counts as SL. Trades still open at the end of a period are left out.
"""
import argparse
import csv
import itertools
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import indicator as ind  # noqa: E402

DATA = ROOT / "backtest" / "data"
OUT = ROOT / "backtest" / "results"

SESSIONS = [("Asia 00-07", 0, 7), ("London 07-13", 7, 13), ("New York 13-21", 13, 21), ("Late 21-24", 21, 24)]

GRID = {                       # small on purpose: few knobs, coarse steps
    "cisd_run": [1, 2, 3],
    "doji": [0.05, 0.10, 0.20],
    "conf_window": [0, 15],
    "ifvg_min": [0.0, 0.30],
    "min_zone": [0.0, 1.0],
}


def load():
    files = sorted(DATA.glob("XAUUSD_M1_*.csv"))
    if not files:
        sys.exit("No data. Run: python backtest/fetch_histdata.py 2025-11 2026-11")
    a = np.vstack([np.loadtxt(f, delimiter=",", skiprows=1) for f in files])
    a = a[np.argsort(a[:, 0], kind="stable")]
    keep = np.r_[True, np.diff(a[:, 0]) > 0]                  # drop duplicate minutes
    a = a[keep]
    return a[:, 0].astype(np.int64), a[:, 1], a[:, 2], a[:, 3], a[:, 4]


def ts(s):
    return int(datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())


def trades_of(res, t, lo, hi, H, L, n, cfg, use_be):
    out = []
    for s in res["signals"]:
        if not lo <= s["time"] < hi:
            continue
        r, m, R, be_bar = ind.simulate(s, H, L, n, cfg["spread"], cfg["slip"], use_be)
        if r == "open":
            continue
        hour = datetime.fromtimestamp(s["time"], timezone.utc).hour
        sess = next(name for name, a, b in SESSIONS if a <= hour < b)
        out.append({"time": s["time"], "dir": s["dir"], "conf": "+".join(s["types"]), "result": r, "R": R,
                    "session": sess, "risk": s["risk"], "tp2": s["tp2"] is not None, "be_level": s["be"] is not None,
                    "bars": m - s["bar"]})
    return out


def stats(tr):
    if not tr:
        return {"trades": 0, "win%": 0.0, "netR": 0.0, "PF": 0.0, "maxDD": 0.0, "streak": 0, "avgR": 0.0}
    R = np.array([x["R"] for x in tr])
    wins = sum(1 for x in tr if x["result"] == "tp")
    gain, loss = R[R > 0].sum(), -R[R < 0].sum()
    eq = np.cumsum(R)
    dd = float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]))
    streak = best = 0
    for r in R:
        streak = streak + 1 if r < 0 else 0
        best = max(best, streak)
    return {"trades": len(tr), "win%": 100.0 * wins / len(tr), "netR": float(R.sum()),
            "PF": float(gain / loss) if loss > 0 else float("inf"), "maxDD": dd, "streak": best,
            "avgR": float(R.mean())}


def row(name, s):
    return "| %s | %d | %.1f%% | %+.1f | %.2f | %.1f | %d | %+.3f |" % (
        name, s["trades"], s["win%"], s["netR"], s["PF"], s["maxDD"], s["streak"], s["avgR"])


HEAD = "| | Trades | Win rate | Net R | Profit factor | Max DD (R) | Longest losing streak | Avg R |\n|---|---|---|---|---|---|---|---|"


def kill_table(res, t, lo, hi):
    touched = [z for z in res["zones"] if z.touch is not None and lo <= int(t[z.touch]) < hi]
    out = {}
    for z in touched:
        key = "signal" if z.state == "signal" else z.why if z.state == "dead" else "still active"
        out[key] = out.get(key, 0) + 1
    return len(touched), out


def report_block(title, tr, res, t, lo, hi):
    lines = ["### " + title, "", HEAD, row("All", stats(tr)),
             row("Buys", stats([x for x in tr if x["dir"] > 0])), row("Sells", stats([x for x in tr if x["dir"] < 0])), ""]
    lines += ["By session (UTC, signal time):", "", HEAD]
    for name, _, _ in SESSIONS:
        lines.append(row(name, stats([x for x in tr if x["session"] == name])))
    lines += ["", "By confluence (STR = MSS/CISD structure shift):", "", HEAD]
    for c in sorted({x["conf"] for x in tr}):
        lines.append(row(c, stats([x for x in tr if x["conf"] == c])))
    n_t, kills = kill_table(res, t, lo, hi)
    lines += ["", "Touched zones: %d. Outcome of each touched zone:" % n_t, "",
              "| Outcome | Zones | Share |", "|---|---|---|"]
    for k, v in sorted(kills.items(), key=lambda kv: -kv[1]):
        lines.append("| %s | %d | %.1f%% |" % (k, v, 100.0 * v / max(1, n_t)))
    res_counts = {}
    for x in tr:
        res_counts[x["result"]] = res_counts.get(x["result"], 0) + 1
    lines += ["", "Trade results: " + ", ".join("%s %d" % kv for kv in sorted(res_counts.items())),
              "Median risk (SL distance): %.2f. Median candles in trade: %d. TP2 found on %.0f%% of trades." % (
                  float(np.median([x["risk"] for x in tr])) if tr else 0, int(np.median([x["bars"] for x in tr])) if tr else 0,
                  100.0 * sum(x["tp2"] for x in tr) / max(1, len(tr))), ""]
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="2026-07-01", help="first day of the test period")
    ap.add_argument("--start", default="2025-11-01")
    ap.add_argument("--spread", type=float, default=0.33)
    ap.add_argument("--slip", type=float, default=0.10)
    ap.add_argument("--no-tune", action="store_true")
    args = ap.parse_args()

    t, o, h, l, c = load()
    lo, split = ts(args.start), ts(args.split)
    end = int(t[-1]) + 60
    n_train = int(np.searchsorted(t, split))
    H, L = h.tolist(), l.tolist()
    base = dict(ind.DEFAULTS, spread=args.spread, slip=args.slip)
    print("bars %d  from %s to %s  train bars %d" % (len(t), datetime.fromtimestamp(t[0], timezone.utc),
                                                     datetime.fromtimestamp(t[-1], timezone.utc), n_train))

    # ---------------- tuning: train period only (the engine never sees bars after the split)
    tuning = []
    combos = [dict(zip(GRID, v)) for v in itertools.product(*GRID.values())] if not args.no_tune else [{}]
    t0 = time.time()
    for combo in combos:
        cfg = dict(base, **combo)
        res = ind.run_engine(t, o, h, l, c, n_train, cfg)
        for use_be in (True, False):
            st = stats(trades_of(res, t, lo, split, H, L, n_train, cfg, use_be))
            tuning.append((combo, use_be, st))
    print("tuning runs: %d in %.0fs" % (len(combos), time.time() - t0))
    eligible = [x for x in tuning if x[2]["trades"] >= 100] or tuning
    best = max(eligible, key=lambda x: (x[2]["netR"], x[2]["PF"]))

    # ---------------- one test run on the held-out months, with the tuned settings
    cfg_best = dict(base, **best[0], use_be=best[1])
    res_full_best = ind.run_engine(t, o, h, l, c, len(t), cfg_best)
    res_full_def = ind.run_engine(t, o, h, l, c, len(t), base)
    res_train_best = ind.run_engine(t, o, h, l, c, n_train, cfg_best)
    res_train_def = ind.run_engine(t, o, h, l, c, n_train, base)
    tr_train_best = trades_of(res_train_best, t, lo, split, H, L, n_train, cfg_best, best[1])
    tr_test_best = trades_of(res_full_best, t, split, end, H, L, len(t), cfg_best, best[1])
    tr_train_def = trades_of(res_train_def, t, lo, split, H, L, n_train, base, base["use_be"])
    tr_test_def = trades_of(res_full_def, t, split, end, H, L, len(t), base, base["use_be"])
    tr_test_def_nobe = trades_of(res_full_def, t, split, end, H, L, len(t), base, False)
    tr_train_def_nobe = trades_of(res_train_def, t, lo, split, H, L, n_train, base, False)

    OUT.mkdir(parents=True, exist_ok=True)
    for name, tr in (("trades_test_tuned.csv", tr_test_best), ("trades_test_default.csv", tr_test_def)):
        with open(OUT / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(tr[0].keys()) if tr else ["time"])
            w.writeheader()
            w.writerows(tr)

    d0 = datetime.fromtimestamp(max(lo, int(t[0])), timezone.utc).date()
    d1 = datetime.fromtimestamp(int(t[-1]), timezone.utc).date()
    md = ["# Backtest: XAUUSD 15m FVG / 1m confirmation", "",
          "Data: HistData.com XAUUSD 1m bid bars, %s to %s (UTC), %d bars. Train %s to %s, test %s to %s." % (
              d0, d1, len(t), d0, args.split, args.split, d1),
          "Costs: spread %.2f + slippage %.2f per market fill; SL buffer = spread. SL counts first when a candle "
          "reaches both SL and TP. TP1 = %gR. Open trades at the end of a period are left out." % (
              args.spread, args.slip, base["rr"]),
          "R is measured against the planned risk (entry close to SL), so a full TP is a little under +2R and a "
          "full SL a little worse than -1R after costs.", "",
          "## Summary", "", HEAD,
          row("Train, default settings", stats(tr_train_def)),
          row("Train, default, no BE", stats(tr_train_def_nobe)),
          row("Train, tuned", stats(tr_train_best)),
          row("**Test, tuned (held out)**", stats(tr_test_best)),
          row("Test, default settings", stats(tr_test_def)),
          row("Test, default, no BE", stats(tr_test_def_nobe)), "",
          "Tuned settings (chosen on train only, by net R with at least 100 trades): `%s`, move SL to BE: %s" % (
              best[0], best[1]),
          "Default settings: `%s`" % {k: base[k] for k in GRID}, "",
          "## Tuning grid (train period)", "", "| Settings | BE | Trades | Win rate | Net R | PF |", "|---|---|---|---|---|---|"]
    for combo, use_be, st in sorted(tuning, key=lambda x: -x[2]["netR"])[:15]:
        md.append("| `%s` | %s | %d | %.1f%% | %+.1f | %.2f |" % (combo, use_be, st["trades"], st["win%"], st["netR"], st["PF"]))
    md.append("| ... %d more combinations | | | | | |" % max(0, len(tuning) - 15))
    pos = sum(1 for x in tuning if x[2]["netR"] > 0)
    md += ["", "Combinations with positive net R on train: %d of %d." % (pos, len(tuning)), "",
           "## Details", ""]
    md += report_block("Test period, tuned settings", tr_test_best, res_full_best, t, split, end)
    md += report_block("Test period, default settings", tr_test_def, res_full_def, t, split, end)
    md += report_block("Train period, default settings", tr_train_def, res_train_def, t, lo, split)
    (OUT / "report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:24]))
    print("wrote", OUT / "report.md")


if __name__ == "__main__":
    main()
