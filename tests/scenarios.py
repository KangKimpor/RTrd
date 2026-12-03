"""The six chart examples from the strategy partner, rebuilt as synthetic 1m candles.

Each builder returns (chart, info). They follow the annotated sequence in each photo
(white = bullish, blue = bearish); they are not pixel copies of the photos. Neighbouring
bars overlap unless a 1m FVG is part of the example (`info["fvgs"]` lists the intended ones).
"""
from candles import Chart, bearish_zone, bullish_zone


def example1():
    """Valid BUY (Engulfing + IFVG): price enters the 15m FVG with a doji, prints a red candle,
    then a bullish engulfing closes above a 1m bearish FVG made on the way down. SL below that low."""
    ch = Chart()
    zone = bullish_zone(ch)
    ch.flat(4018, 6)
    ch.walk(4017, 2)
    ch.bar(4017.0, 4017.6, 4015.3, 4015.5)
    a = ch.bar(4015.5, 4016.8, 4012.9, 4013.0)
    ch.bar(4013.0, 4015.4, 4010.3, 4010.5)          # displacement
    fvg = ch.bar(4010.5, 4012.0, 4008.8, 4009.0)    # high < low of A: 1m bearish FVG [4012.0, 4012.9]
    touch = ch.bar(4009.0, 4010.4, 4007.5, 4009.0)  # doji enters the zone (neither colour)
    ch.bar(4009.0, 4009.2, 4006.5, 4007.8)          # red: swing low 4006.5
    sig = ch.bar(4007.8, 4013.4, 4006.9, 4013.2)    # green engulfing, closes above the FVG -> BUY
    ch.walk(4030, 15)
    return ch, {"zone": zone, "dir": 1, "touch": touch, "signal": sig, "needs": {"ENG", "IFVG"},
                "fvgs": [fvg], "first": a - 3}


def example2():
    """Valid SELL (Engulfing + IFVG): a wick above the zone that closes back inside becomes the
    swing high, then a bearish engulfing closes below a 1m bullish FVG."""
    ch = Chart()
    zone = bearish_zone(ch)
    ch.flat(4022, 6)
    first = ch.bar(4022.0, 4024.6, 4021.9, 4024.5)
    ch.bar(4024.5, 4027.6, 4022.2, 4027.5)
    fvg = ch.bar(4027.5, 4030.7, 4025.2, 4030.5)    # low > 2-back high: 1m bullish FVG [4024.6, 4025.2]
    touch = ch.bar(4030.5, 4032.6, 4027.5, 4032.3)  # enters the zone, closes inside
    ch.bar(4032.3, 4041.0, 4030.6, 4036.5)          # wick above the zone, closes inside
    sig = ch.bar(4036.5, 4037.5, 4024.0, 4024.2)    # bearish engulfing below the FVG -> SELL
    ch.walk(3985, 25)
    return ch, {"zone": zone, "dir": -1, "touch": touch, "signal": sig, "needs": {"ENG", "IFVG"},
                "fvgs": [fvg], "first": first}


def example3():
    """Valid SELL (Engulfing + MSS): only the wick of the red candle that completes the swing pair
    touches the zone. A bearish engulfing then closes below the latest swing low."""
    ch = Chart()
    zone = bearish_zone(ch)
    ch.flat(4022, 6)
    first = ch.bar(4022.0, 4025.6, 4021.9, 4025.5)
    ch.bar(4025.5, 4028.2, 4022.3, 4028.0)
    ch.bar(4028.0, 4031.4, 4025.5, 4031.0)          # green, below the zone
    touch = ch.bar(4031.0, 4032.2, 4028.1, 4029.5)  # red, wick touches 4032: swing high 4032.2
    ch.bar(4029.5, 4029.8, 4027.4, 4027.6)
    ch.bar(4027.6, 4028.5, 4027.3, 4028.3)          # small green: latest swing low 4027.3
    sig = ch.bar(4028.3, 4028.6, 4023.3, 4023.5)    # bearish engulfing closes below 4027.3 -> SELL
    ch.walk(4000, 12)
    return ch, {"zone": zone, "dir": -1, "touch": touch, "signal": sig, "needs": {"ENG", "STR"},
                "fvgs": [], "first": first}


def example4():
    """Invalid BUY: price enters the zone, makes a swing low and shifts structure (MSS = one
    confluence only), then resweeps that low inside the zone. The zone dies, so the later
    engulfing + MSS candle must not signal."""
    ch = Chart()
    zone = bullish_zone(ch)
    ch.flat(4018, 6)
    first = ch.bar(4018.0, 4019.0, 4017.7, 4018.8)
    ch.bar(4018.8, 4019.1, 4016.9, 4017.0)          # green -> red: swing high 4019.1 (MSS level)
    ch.bar(4017.0, 4018.0, 4014.3, 4014.5)
    ch.bar(4014.5, 4017.0, 4011.8, 4012.0)
    ch.bar(4012.0, 4014.4, 4009.4, 4009.6)
    touch = ch.bar(4009.6, 4011.9, 4005.8, 4006.2)  # enters the zone
    ch.bar(4006.2, 4009.5, 4005.9, 4007.4)          # green: swing low 4005.8, not an engulfing
    ch.bar(4007.4, 4010.2, 4006.0, 4010.0)
    ch.bar(4010.0, 4013.2, 4009.3, 4013.0)
    ch.bar(4013.0, 4016.3, 4010.1, 4016.0)
    mss = ch.bar(4016.0, 4019.8, 4013.1, 4019.6)    # closes above 4019.1: structure, 1 of 3
    ch.bar(4019.6, 4019.9, 4015.8, 4016.0)
    ch.bar(4016.0, 4019.7, 4011.8, 4012.0)
    ch.bar(4012.0, 4015.9, 4008.0, 4008.5)
    sweep = ch.bar(4008.5, 4011.9, 4005.5, 4006.5)  # wick below 4005.8: resweep (closes inside the zone)
    late = ch.bar(4006.5, 4020.4, 4006.3, 4020.2)   # engulfing + MSS after the zone died: no trade
    ch.walk(4030, 10)
    return ch, {"zone": zone, "dir": 1, "touch": touch, "mss": mss, "sweep": sweep, "late": late,
                "fvgs": [], "first": first}


def example5():
    """Valid SELL in choppy price (CISD + IFVG): the swing high (a wick above the zone) is never
    resweept and no candle closes above the zone. A 1m weak low between entry and TP1 is the
    draw on liquidity: when it is taken the indicator says Set BE (TP2/BE timeframe = 1m here)."""
    ch = Chart()
    zone = bearish_zone(ch)
    first = ch.bar(4022.0, 4022.2, 4020.3, 4020.5)
    ch.bar(4020.5, 4021.7, 4019.8, 4021.5)          # weak low 4019.8 (draw on liquidity)
    ch.bar(4021.5, 4023.2, 4021.3, 4023.0)
    ch.bar(4023.0, 4026.2, 4021.6, 4026.0)
    fvg = ch.bar(4026.0, 4029.3, 4024.0, 4029.0)    # 1m bullish FVG [4023.2, 4024.0]
    ch.bar(4029.0, 4031.3, 4025.9, 4031.0)
    touch = ch.bar(4031.0, 4033.2, 4029.0, 4033.0)
    ch.bar(4033.0, 4039.0, 4031.2, 4035.0)          # wick above the zone, closes inside
    swing = ch.bar(4035.0, 4035.2, 4033.1, 4033.5)  # red: swing high 4039.0
    ch.bar(4033.5, 4034.0, 4030.8, 4031.0)          # chop starts
    ch.bar(4031.0, 4033.2, 4030.6, 4032.0)
    ch.bar(4032.0, 4036.0, 4031.8, 4034.5)
    ch.bar(4034.5, 4037.8, 4033.0, 4033.8)          # wick above the zone, below the swing high
    struct = ch.bar(4033.8, 4034.0, 4029.8, 4030.0)  # structure: 1 of 3 -> Waiting for confirmation
    ch.bar(4030.0, 4033.1, 4029.6, 4030.8)
    ch.bar(4030.6, 4031.2, 4028.7, 4029.0)
    ch.bar(4029.0, 4030.7, 4028.8, 4030.5)          # run of up-closed candles ...
    ch.bar(4030.5, 4032.2, 4028.6, 4032.0)
    ch.bar(4032.0, 4033.4, 4030.6, 4033.0)
    ch.bar(4033.0, 4034.0, 4032.0, 4033.0)          # doji
    sig = ch.bar(4033.0, 4033.2, 4022.3, 4022.5)    # closes below the run's open (CISD) and the FVG (IFVG)
    ch.bar(4022.5, 4022.5, 4020.3, 4020.5)
    be = ch.bar(4020.5, 4021.0, 4018.0, 4018.5)     # takes the 4019.8 weak low: Set BE
    ch.walk(3985, 30)
    return ch, {"zone": zone, "dir": -1, "touch": touch, "swing_bar": swing, "struct": struct, "signal": sig,
                "be": be, "needs": {"STR", "IFVG"}, "fvgs": [fvg], "first": first}


def example6():
    """Invalid SELL: a 1m candle closes above the bearish zone (its far side). The zone is dead,
    so the later structure shift + engulfing move down is not a trade."""
    ch = Chart()
    zone = bearish_zone(ch)
    ch.flat(4022, 6)
    first = ch.bar(4022.0, 4026.2, 4021.9, 4026.0)
    ch.bar(4026.0, 4029.7, 4022.3, 4029.5)
    touch = ch.bar(4029.5, 4033.2, 4026.1, 4033.0)
    close_out = ch.bar(4033.0, 4039.0, 4029.6, 4038.5)  # body closes above 4037
    ch.bar(4038.5, 4039.2, 4032.9, 4036.0)
    ch.bar(4036.0, 4038.0, 4032.8, 4033.4)
    ch.bar(4033.4, 4035.5, 4032.0, 4035.0)
    late = ch.bar(4035.0, 4035.3, 4022.0, 4022.4)       # engulfing + structure: must not trade
    ch.walk(4000, 10)
    return ch, {"zone": zone, "dir": -1, "touch": touch, "close_out": close_out, "late": late,
                "fvgs": [], "first": first}


ALL = [example1, example2, example3, example4, example5, example6]
VALID = {"example1", "example2", "example3", "example5"}
