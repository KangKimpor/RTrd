# Strategy rules as coded (indicator.py v1.0)

XAUUSD. Zones come from 15m candles; everything else runs on closed 1m candles. Every rule below is
in `run_engine` in `indicator.py`, and the chart script and the backtest call the same function.
Settings are shown as `key = default`.

## 1. Zones: untouched 15m FVGs

- A bullish FVG exists when `low[i] > high[i-2]` on 15m candles. The zone is `high[i-2]` to `low[i]`.
- A bearish FVG exists when `high[i] < low[i-2]`. The zone is `high[i]` to `low[i-2]`.
- 15m candles are built from the 1m data. A zone exists only after 15m candle `i` has closed, so from the
  first 1m candle after it.
- `min_zone = 0`: the smallest zone height in dollars (0 = all zones).
- Overlapping untouched zones on the same side are merged into one zone (their union), as you described:
  4000-4005 and 4000-4008 make one zone, 4000-4008. Zones that don't overlap stay separate, and each can
  give its own signal.
- Manual zones: the `manual` setting takes `4010-4015B; 4060-4066S` (B = buy zone, S = sell zone). Use it
  for zones older than the loaded history.

## 2. Touch

The first closed 1m candle whose range enters the zone makes the zone active. From then on the zone can
only signal once or die. A dead zone never comes back.

## 3. Protected swing (2 candles)

- Buy: a red candle and then a green candle. The swing is the lower of the two lows.
- Sell: a green candle and then a red candle. The swing is the higher of the two highs.
- The swing is confirmed when the second candle closes.
- A doji is neither red nor green: `doji = 0.10` means a body at or below 10% of the candle's range.
- The pair counts if its second candle is the touch candle or later (your answer to Q1, option A: one
  candle inside the zone is enough).
- Your answer to Q2 (option C): the swing must be made in the zone. A wick through the far side is fine.
  So the swing extreme must be inside the zone or beyond its far side. If the first pair after the touch
  has its extreme outside the zone on the near side, the zone dies (`swing_out`).

## 4. What kills a zone

| Reason | Rule |
|---|---|
| `close` | A 1m body closes beyond the zone's **far** side (below a buy zone, above a sell zone), before or after the swing. |
| `swing_out` | The first swing after the touch is outside the zone on the near side. |
| `resweep` | After the swing is confirmed, any wick reaches beyond it (`sweep_tol = 0` dollars allowed). |
| `expiry` | `expiry = 0` (off). With N > 0, the zone dies N 1m candles after the touch. |
| `dup` | Two zones on the same side signal on the same candle. Only the zone touched first sends the signal. |

**Interpretation to check with you.** Q2 said "any form of candle body closure outside the zone is
invalid". Examples 1, 2 and 3 all have candles that close outside the zone on the **near** side (price
moving away towards the target) before the signal, and you marked them as valid. So the script kills a
zone only for a close beyond the far side. If you meant both sides, it is a one-line change. With that
change, examples 1, 2, 3 and 5 would stop signalling.

## 5. Confluences (2 of 3, on closed 1m candles after the touch)

1. **Engulfing (ENG).** The candle's body fully covers the previous candle's body, and the previous candle
   has the opposite colour. Equal edges count.
2. **Inverse FVG (IFVG).** A 1m FVG against the trade (a bearish FVG for a buy) that formed no earlier
   than `ifvg_back = 30` candles before the touch. It counts when a candle first closes through it.
   `ifvg_min = 0` is the smallest gap in dollars.
3. **Structure (STR): MSS or CISD.** They count as one confluence.
   - MSS: a close beyond the latest opposite 2-candle swing that hasn't been broken yet (for a buy, a
     close above the latest swing high).
   - CISD (from your ICT pictures): take the latest run of at least `cisd_run = 2` consecutive candles of
     one colour. For a buy that is a run of down-closed candles. CISD happens when an up-closed candle
     closes above the open of that run. Sells are the mirror.
   - Why the default is 2 and not 1: with a run of 1, every bullish engulfing of a red candle is also a
     CISD. That would make ENG and CISD count as two confluences on the same candle.
- `conf_window = 0` (any time). With N > 0, a confluence counts only if it happened in the last N
  candles, so the two must be close in time.
- Order: the swing must be confirmed first. Confluences that happen before the swing still count, as long
  as they happened after the touch.

## 6. Alerts and signal

| Alert | When |
|---|---|
| `WAIT BUY` / `WAIT SELL` | The first time a zone has 1 confluence. Note: "Waiting for confirmation on Buy Setup …" |
| `BUY NOW` / `SELL NOW` | The swing is confirmed and 2 confluences are live, on the close of that candle. Sends entry, SL, TP (= TP1); TP2 is in the note. |
| `SET BE` | The break-even level is taken after entry. |

Alerts are only sent for the last closed candle. GecTerminal removes duplicates by bar time and stage, so
running the script again does not repeat an alert.

## 7. Risk

- Entry: the close of the confirming candle.
- SL: the swing ∓ `spread = 0.33`.
- TP1: `rr = 2` R.
- TP2: the nearest untaken level beyond TP1, on `tp2_tf = 5` minute candles. A level is:
  - the near edge of an FVG;
  - an order block (the last opposite candle before the move that made the FVG);
  - an IFVG;
  - a weak high or low (a 2-candle swing).

  Untaken means price has not traded through it since it formed. Levels are searched back up to
  `tp_look = 4320` 1m candles (3 days).
- BE: the nearest untaken weak high or low between entry and TP1. When price takes it, the script sends
  `SET BE`.

## 8. Results on the chart and in the backtest

- Fills include `spread` and `slip = 0.10`: buys fill on the ask, and sell stops and targets trigger on
  the ask.
- If one candle reaches both SL and TP, the trade counts as SL.
- With `use_be`, the stop moves to the fill price from the candle after the BE level is taken.

## 9. No repainting

- Only closed candles are used. In `forming = auto`, the last candle counts as still forming if the time
  now is less than 60 s after its open.
- Zones use complete 15m candles only.
- TP2 and BE levels use only candles that existed at the signal.
- `tests/test_no_repaint.py` runs the engine on data cut at hundreds of points and checks that the past
  never changes, using both random and real data.
