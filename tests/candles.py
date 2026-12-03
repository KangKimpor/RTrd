"""Tiny builder for synthetic 1m candles used by the tests."""
import numpy as np

T0 = 1_780_000_200  # a 15-minute boundary (UTC)
assert T0 % 900 == 0


class Chart:
    def __init__(self, t0=T0):
        self.t0 = t0
        self.rows = []

    def __len__(self):
        return len(self.rows)

    @property
    def last_close(self):
        return self.rows[-1][3]

    def bar(self, o, h, l, c):
        """Append one 1m candle; h and l are widened to cover the body if needed."""
        h, l = max(h, o, c), min(l, o, c)
        self.rows.append((float(o), float(h), float(l), float(c)))
        return len(self.rows) - 1

    def body(self, o, c, up=0.0, dn=0.0):
        """Candle from open to close with optional upper / lower wick sizes."""
        return self.bar(o, max(o, c) + up, min(o, c) - dn, c)

    def candle15(self, o, h, l, c):
        """Fifteen 1m candles that make one 15m candle with exactly this OHLC (no 1m wicks)."""
        pts = [o, l, h, c] if c >= o else [o, h, l, c]
        path = np.interp(np.linspace(0, 3, 16), [0, 1, 2, 3], pts)
        for a, b in zip(path[:-1], path[1:]):
            s = abs(b - a)  # wicks overlap the neighbours, so the 1m bars leave no 1m FVGs
            self.bar(a, min(max(a, b) + s, h), max(min(a, b) - s, l), b)

    def flat(self, price, count, wiggle=0.3):
        """Quiet, overlapping candles around a price (no gaps, alternating colours)."""
        for k in range(count):
            a = price + (wiggle / 2 if k % 2 else -wiggle / 2)
            b = price - (wiggle / 2 if k % 2 else -wiggle / 2)
            self.bar(a, max(a, b) + 0.1, min(a, b) - 0.1, b)

    def walk(self, to, steps):
        """Move from the last close to `to` in equal steps with overlapping wicks (no 1m FVGs)."""
        p = self.last_close
        d = (to - p) / steps
        for _ in range(steps):
            self.bar(p, max(p, p + d) + abs(d), min(p, p + d) - abs(d), p + d)
            p += d

    def fvgs(self, start=0):
        """All 1m FVGs from bar `start`: (k, 'bull'|'bear', bottom, top)."""
        out = []
        r = self.rows
        for k in range(max(2, start), len(r)):
            if r[k][2] > r[k - 2][1]:
                out.append((k, "bull", r[k - 2][1], r[k][2]))
            elif r[k][1] < r[k - 2][2]:
                out.append((k, "bear", r[k][1], r[k - 2][2]))
        return out

    def arrays(self):
        a = np.array(self.rows, dtype=float)
        t = self.t0 + 60 * np.arange(len(self.rows), dtype=np.int64)
        return t, a[:, 0], a[:, 1], a[:, 2], a[:, 3]


def bullish_zone(ch):
    """Three 15m candles leaving a bullish FVG [4003, 4008]; price ends at 4018."""
    ch.candle15(4000, 4003, 3999, 4002)
    ch.candle15(4002, 4016, 4001, 4015)
    ch.candle15(4015, 4019, 4008, 4018)
    return 4003.0, 4008.0


def bearish_zone(ch):
    """Three 15m candles leaving a bearish FVG [4032, 4037]; price ends at 4022."""
    ch.candle15(4040, 4041, 4037, 4038)
    ch.candle15(4038, 4039, 4024, 4025)
    ch.candle15(4025, 4032, 4021, 4022)
    return 4032.0, 4037.0
