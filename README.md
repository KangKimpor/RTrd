# FVG15 1m Confirm: XAUUSD indicator for GecTerminal

A Python Developer Script that does three things:

- marks untouched 15m Fair Value Gaps on a 1m XAUUSD chart;
- waits for a protected 2-candle swing inside a zone and for 2 of 3 confluences (engulfing, inverse FVG,
  MSS/CISD);
- alerts `WAIT`, `BUY NOW` / `SELL NOW` (with entry, SL, TP1, TP2) and `SET BE`.

The full rules, with every default, are in [docs/strategy.md](docs/strategy.md).

## Install in GecTerminal

1. Open a **1m** XAUUSD chart and then the **Developer Script** panel.
2. Paste all of `indicator.py`.
3. Click **Run & Apply**, then **Save to Local Library**.

Do **not** use Publish: GecTerminal publishes Python scripts as open source.

Settings are in the script's gear dialog, in four groups: Zones and setups, Confluence, Risk and targets, Display and alerts. On a
chart other than 1m, the dashboard shows a warning and nothing else runs.

### History limit and manual zones

The chart loads about 2000 1m candles (about 33 hours), so FVGs older than that are not found. The
dashboard shows where the loaded history starts. To add older zones, type them into **Manual zones**, for
example:

```
4010-4015B; 4060-4066S
```

`B` is a buy (bullish) zone and `S` is a sell (bearish) zone. They are treated like normal untouched zones.

### What is drawn

- Live zones as boxes. Used and dead zones are faded and labelled with the reason.
- The protected swing.
- Small markers for each confluence.
- BUY / SELL arrows, and lines for Entry, SL, TP1, TP2 and BE.
- Outcome markers (TP / SL / BE).
- A dashboard with:
  - the current setup and its confluence count;
  - the last signal;
  - results on the loaded candles, after costs;
  - zone kill counts;
  - run time.

## Tests

```
pip install -r requirements.txt
python -m pytest tests -q
```

- **The six examples:** rebuilt as synthetic candles in `tests/scenarios.py`. Examples 1, 2, 3 and 5 must
  signal; 4 and 6 must not.
- **Rule checks:** each rule has a small check.
- **No-repaint proof:** the past never changes when more candles arrive.
- **Sandbox runs:** the script runs in a copy of GecTerminal's Python sandbox, with the same allowed
  imports, output caps, text lengths and alert rules, and must stay well under the 3 s time limit.

## Backtest

```
python backtest/fetch_histdata.py 2025-11 2026-11   # free HistData.com 1m bars, saved to backtest/data/ (not committed)
python backtest/run_backtest.py                     # writes backtest/results/report.md
```

The backtest imports `run_engine` from `indicator.py`, so it uses exactly the chart's logic.

- **Costs:** spread 0.33 plus slippage 0.10.
- **Same-candle rule:** if one candle reaches both SL and TP, SL counts first.
- **Tuning:** a small grid of 72 settings, each with and without BE. It uses only the first 8 months
  (Nov 2025 to Jun 2026).
- **Test:** the chosen settings run once on Jul to Nov 2026.

### Results (2 Nov 2025 to 13 Nov 2026)

| | Trades | Win rate | Net R | Profit factor | Max DD (R) | Longest losing streak |
|---|---|---|---|---|---|---|
| Train, default settings | 934 | 26.1% | −59.9 | 0.89 | 66.2 | 16 |
| Train, best of grid | 700 | 34.7% | −15.2 | 0.97 | 36.4 | 13 |
| **Test, best of grid (held out)** | 364 | 36.3% | **+4.8** | 1.02 | 22.9 | 9 |
| Test, default settings | 540 | 25.2% | −58.2 | 0.82 | 74.2 | 18 |

**In plain words: the strategy as specified loses money after costs.**

- None of the 144 settings were profitable on the training months.
- The best of them broke about even on the held-out months: +4.8R over 364 trades, profit factor 1.02.
  That is noise, not an edge.
- Moving the SL to break-even made no consistent difference. With the default settings it helped on the
  training months (−59.9R with it, −80.8R without) and hurt on the test months (−58.2R with it, −43.1R
  without). It lowers the win rate (about 25% against 33%). The typical BE level is about 1R from entry,
  halfway to TP1.
- About a third of touched zones die from a resweep of the swing.

The full report is in [backtest/results/report.md](backtest/results/report.md). It has results by session
and by confluence pair, and the kill reasons.

**Data caveat:** HistData gives bid prices only. Ask-side fills are approximated with the fixed spread.

## Files

| Path | What |
|---|---|
| `indicator.py` | The GecTerminal script. Paste this. |
| `docs/strategy.md` | Rules as coded, the settings, and how your answers were interpreted. |
| `tests/` | Example scenarios, rule tests, the no-repaint proof and a sandbox emulator. |
| `backtest/` | Data download, backtest runner and report. |
