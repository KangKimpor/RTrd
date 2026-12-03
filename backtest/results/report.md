# Backtest: XAUUSD 15m FVG / 1m confirmation

Data: HistData.com XAUUSD 1m bid bars, 2025-11-02 to 2026-11-13 (UTC), 366307 bars. Train 2025-11-02 to 2026-07-01, test 2026-07-01 to 2026-11-13.
Costs: spread 0.33 + slippage 0.10 per market fill; SL buffer = spread. SL counts first when a candle reaches both SL and TP. TP1 = 2R. Open trades at the end of a period are left out.
R is measured against the planned risk (entry close to SL), so a full TP is a little under +2R and a full SL a little worse than -1R after costs.

## Summary

| | Trades | Win rate | Net R | Profit factor | Max DD (R) | Longest losing streak | Avg R |
|---|---|---|---|---|---|---|---|
| Train, default settings | 934 | 26.1% | -59.9 | 0.89 | 66.2 | 16 | -0.064 |
| Train, default, no BE | 934 | 32.8% | -80.8 | 0.88 | 86.4 | 13 | -0.086 |
| Train, tuned | 700 | 34.7% | -15.2 | 0.97 | 36.4 | 13 | -0.022 |
| **Test, tuned (held out)** | 364 | 36.3% | +4.8 | 1.02 | 22.9 | 9 | +0.013 |
| Test, default settings | 540 | 25.2% | -58.2 | 0.82 | 74.2 | 18 | -0.108 |
| Test, default, no BE | 540 | 33.5% | -43.1 | 0.89 | 70.2 | 12 | -0.080 |

Tuned settings (chosen on train only, by net R with at least 100 trades): `{'cisd_run': 3, 'doji': 0.2, 'conf_window': 15, 'ifvg_min': 0.3, 'min_zone': 1.0}`, move SL to BE: False
Default settings: `{'cisd_run': 2, 'doji': 0.1, 'conf_window': 0, 'ifvg_min': 0.0, 'min_zone': 0.0}`

## Tuning grid (train period)

| Settings | BE | Trades | Win rate | Net R | PF |
|---|---|---|---|---|---|
| `{'cisd_run': 3, 'doji': 0.2, 'conf_window': 15, 'ifvg_min': 0.3, 'min_zone': 1.0}` | False | 700 | 34.7% | -15.2 | 0.97 |
| `{'cisd_run': 3, 'doji': 0.2, 'conf_window': 15, 'ifvg_min': 0.3, 'min_zone': 1.0}` | True | 700 | 27.9% | -15.3 | 0.96 |
| `{'cisd_run': 3, 'doji': 0.2, 'conf_window': 0, 'ifvg_min': 0.3, 'min_zone': 1.0}` | True | 703 | 27.9% | -16.8 | 0.96 |
| `{'cisd_run': 3, 'doji': 0.2, 'conf_window': 15, 'ifvg_min': 0.0, 'min_zone': 1.0}` | False | 734 | 34.7% | -17.8 | 0.97 |
| `{'cisd_run': 3, 'doji': 0.2, 'conf_window': 0, 'ifvg_min': 0.3, 'min_zone': 1.0}` | False | 703 | 34.6% | -18.6 | 0.96 |
| `{'cisd_run': 3, 'doji': 0.2, 'conf_window': 0, 'ifvg_min': 0.0, 'min_zone': 1.0}` | False | 736 | 34.6% | -20.1 | 0.96 |
| `{'cisd_run': 3, 'doji': 0.2, 'conf_window': 15, 'ifvg_min': 0.0, 'min_zone': 1.0}` | True | 734 | 28.2% | -21.0 | 0.95 |
| `{'cisd_run': 3, 'doji': 0.2, 'conf_window': 0, 'ifvg_min': 0.0, 'min_zone': 1.0}` | True | 736 | 28.3% | -21.3 | 0.95 |
| `{'cisd_run': 1, 'doji': 0.2, 'conf_window': 15, 'ifvg_min': 0.3, 'min_zone': 1.0}` | False | 790 | 34.8% | -21.9 | 0.96 |
| `{'cisd_run': 1, 'doji': 0.2, 'conf_window': 0, 'ifvg_min': 0.3, 'min_zone': 1.0}` | False | 790 | 34.8% | -22.0 | 0.96 |
| `{'cisd_run': 1, 'doji': 0.2, 'conf_window': 15, 'ifvg_min': 0.3, 'min_zone': 1.0}` | True | 790 | 29.2% | -24.4 | 0.95 |
| `{'cisd_run': 1, 'doji': 0.2, 'conf_window': 0, 'ifvg_min': 0.3, 'min_zone': 1.0}` | True | 790 | 29.2% | -24.4 | 0.95 |
| `{'cisd_run': 3, 'doji': 0.2, 'conf_window': 15, 'ifvg_min': 0.3, 'min_zone': 0.0}` | True | 796 | 27.0% | -29.8 | 0.93 |
| `{'cisd_run': 1, 'doji': 0.2, 'conf_window': 0, 'ifvg_min': 0.0, 'min_zone': 1.0}` | True | 827 | 29.6% | -31.0 | 0.94 |
| `{'cisd_run': 1, 'doji': 0.2, 'conf_window': 15, 'ifvg_min': 0.0, 'min_zone': 1.0}` | True | 827 | 29.6% | -31.0 | 0.94 |
| ... 129 more combinations | | | | | |

Combinations with positive net R on train: 0 of 144.

## Details

### Test period, tuned settings

| | Trades | Win rate | Net R | Profit factor | Max DD (R) | Longest losing streak | Avg R |
|---|---|---|---|---|---|---|---|
| All | 364 | 36.3% | +4.8 | 1.02 | 22.9 | 9 | +0.013 |
| Buys | 170 | 37.1% | -0.6 | 0.99 | 22.3 | 8 | -0.004 |
| Sells | 194 | 35.6% | +5.5 | 1.04 | 11.6 | 10 | +0.028 |

By session (UTC, signal time):

| | Trades | Win rate | Net R | Profit factor | Max DD (R) | Longest losing streak | Avg R |
|---|---|---|---|---|---|---|---|
| Asia 00-07 | 117 | 36.8% | +2.6 | 1.03 | 10.2 | 6 | +0.022 |
| London 07-13 | 84 | 44.0% | +21.0 | 1.41 | 4.8 | 4 | +0.250 |
| New York 13-21 | 131 | 35.1% | -1.4 | 0.98 | 16.5 | 10 | -0.011 |
| Late 21-24 | 32 | 18.8% | -17.3 | 0.39 | 18.0 | 7 | -0.541 |

By confluence (STR = MSS/CISD structure shift):

| | Trades | Win rate | Net R | Profit factor | Max DD (R) | Longest losing streak | Avg R |
|---|---|---|---|---|---|---|---|
| ENG+IFVG | 68 | 32.4% | -7.8 | 0.85 | 15.4 | 10 | -0.115 |
| ENG+IFVG+STR | 53 | 34.0% | -2.8 | 0.93 | 17.0 | 9 | -0.053 |
| ENG+STR | 85 | 38.8% | +6.4 | 1.11 | 11.7 | 6 | +0.076 |
| IFVG+STR | 158 | 37.3% | +9.0 | 1.09 | 10.6 | 10 | +0.057 |

Touched zones: 1383. Outcome of each touched zone:

| Outcome | Zones | Share |
|---|---|---|
| resweep | 572 | 41.4% |
| signal | 364 | 26.3% |
| close | 321 | 23.2% |
| swing_out | 125 | 9.0% |
| dup | 1 | 0.1% |

Trade results: sl 232, tp 132
Median risk (SL distance): 4.75. Median candles in trade: 21. TP2 found on 92% of trades.

### Test period, default settings

| | Trades | Win rate | Net R | Profit factor | Max DD (R) | Longest losing streak | Avg R |
|---|---|---|---|---|---|---|---|
| All | 540 | 25.2% | -58.2 | 0.82 | 74.2 | 18 | -0.108 |
| Buys | 255 | 24.7% | -36.9 | 0.76 | 53.6 | 13 | -0.145 |
| Sells | 285 | 25.6% | -21.3 | 0.87 | 27.0 | 11 | -0.075 |

By session (UTC, signal time):

| | Trades | Win rate | Net R | Profit factor | Max DD (R) | Longest losing streak | Avg R |
|---|---|---|---|---|---|---|---|
| Asia 00-07 | 183 | 25.7% | -30.4 | 0.75 | 33.0 | 13 | -0.166 |
| London 07-13 | 124 | 27.4% | +2.4 | 1.04 | 15.1 | 13 | +0.019 |
| New York 13-21 | 194 | 25.3% | -14.2 | 0.87 | 26.4 | 12 | -0.073 |
| Late 21-24 | 39 | 15.4% | -16.0 | 0.40 | 20.7 | 16 | -0.411 |

By confluence (STR = MSS/CISD structure shift):

| | Trades | Win rate | Net R | Profit factor | Max DD (R) | Longest losing streak | Avg R |
|---|---|---|---|---|---|---|---|
| ENG+IFVG | 80 | 26.2% | -13.7 | 0.75 | 22.5 | 8 | -0.171 |
| ENG+IFVG+STR | 109 | 24.8% | -12.9 | 0.80 | 19.5 | 12 | -0.118 |
| ENG+STR | 101 | 25.7% | -17.0 | 0.75 | 21.1 | 10 | -0.168 |
| IFVG+STR | 250 | 24.8% | -14.7 | 0.89 | 30.3 | 14 | -0.059 |

Touched zones: 1915. Outcome of each touched zone:

| Outcome | Zones | Share |
|---|---|---|
| resweep | 680 | 35.5% |
| close | 586 | 30.6% |
| signal | 540 | 28.2% |
| swing_out | 106 | 5.5% |
| dup | 3 | 0.2% |

Trade results: be 114, sl 290, tp 136
Median risk (SL distance): 4.26. Median candles in trade: 14. TP2 found on 94% of trades.

### Train period, default settings

| | Trades | Win rate | Net R | Profit factor | Max DD (R) | Longest losing streak | Avg R |
|---|---|---|---|---|---|---|---|
| All | 934 | 26.1% | -59.9 | 0.89 | 66.2 | 16 | -0.064 |
| Buys | 509 | 25.1% | -43.8 | 0.85 | 58.3 | 26 | -0.086 |
| Sells | 425 | 27.3% | -16.1 | 0.93 | 42.5 | 23 | -0.038 |

By session (UTC, signal time):

| | Trades | Win rate | Net R | Profit factor | Max DD (R) | Longest losing streak | Avg R |
|---|---|---|---|---|---|---|---|
| Asia 00-07 | 303 | 25.7% | -22.9 | 0.87 | 49.7 | 19 | -0.076 |
| London 07-13 | 210 | 24.8% | -20.5 | 0.83 | 24.6 | 12 | -0.098 |
| New York 13-21 | 351 | 27.9% | -10.7 | 0.95 | 28.1 | 25 | -0.031 |
| Late 21-24 | 70 | 22.9% | -5.9 | 0.84 | 14.3 | 10 | -0.084 |

By confluence (STR = MSS/CISD structure shift):

| | Trades | Win rate | Net R | Profit factor | Max DD (R) | Longest losing streak | Avg R |
|---|---|---|---|---|---|---|---|
| ENG+IFVG | 169 | 32.0% | -5.6 | 0.95 | 18.2 | 9 | -0.033 |
| ENG+IFVG+STR | 166 | 25.9% | -10.1 | 0.89 | 14.9 | 12 | -0.061 |
| ENG+STR | 150 | 26.0% | -20.3 | 0.79 | 35.4 | 12 | -0.135 |
| IFVG+STR | 449 | 24.1% | -23.9 | 0.90 | 33.2 | 20 | -0.053 |

Touched zones: 3043. Outcome of each touched zone:

| Outcome | Zones | Share |
|---|---|---|
| resweep | 1029 | 33.8% |
| signal | 934 | 30.7% |
| close | 912 | 30.0% |
| swing_out | 165 | 5.4% |
| dup | 3 | 0.1% |

Trade results: be 197, sl 493, tp 244
Median risk (SL distance): 5.48. Median candles in trade: 12. TP2 found on 89% of trades.

