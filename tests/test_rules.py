"""Single-rule checks on small hand-built charts."""
import numpy as np
import pytest

import indicator as ind
from candles import Chart, bearish_zone, bullish_zone


def engine(ch, **cfg):
    t, o, h, l, c = ch.arrays()
    return ind.run_engine(t, o, h, l, c, len(t), cfg)


def buy_setup_until_swing():
    """Bullish zone [4003, 4008]; price drops in, red then green: swing low 4006.0."""
    ch = Chart()
    bullish_zone(ch)
    ch.flat(4018, 6)
    ch.walk(4010, 6)
    ch.bar(4010.0, 4011.5, 4006.0, 4007.0)     # red, touches the zone
    ch.bar(4007.0, 4008.5, 4006.2, 4007.8)     # green (no engulfing): swing low 4006.0
    return ch


def test_doji_is_neither_colour():
    o = np.array([1.0, 1.0, 1.0]); c = np.array([1.05, 0.9, 1.0])
    h = np.array([1.6, 1.1, 1.5]); l = np.array([0.6, 0.8, 0.5])
    g, r = ind.colours(o, h, l, c, 0.10)
    assert list(g) == [False, False, False]     # body 0.05 of range 1.0 -> doji
    assert list(r) == [False, True, False]


def test_near_side_close_is_allowed_far_side_close_kills():
    ch = buy_setup_until_swing()
    ch.bar(4007.8, 4012.0, 4007.5, 4011.5)     # closes above the bullish zone: fine
    z = engine(ch)["zones"][0]
    assert z.state == "active"
    ch.bar(4011.5, 4011.6, 4006.3, 4006.8)
    ch.bar(4006.8, 4007.0, 4006.1, 4006.6)     # wick to 4006.1 stays above the swing low 4006.0
    assert engine(ch)["zones"][0].state == "active"
    ch2 = buy_setup_until_swing()
    ch2.bar(4007.8, 4008.0, 4002.0, 4007.0)    # wick below the zone AND below the swing low: resweep
    z2 = engine(ch2)["zones"][0]
    assert (z2.state, z2.why) == ("dead", "resweep")


def test_close_below_zone_before_swing_kills():
    ch = Chart()
    bullish_zone(ch)
    ch.flat(4018, 6)
    ch.walk(4010, 6)
    ch.bar(4010.0, 4010.5, 4001.5, 4002.5)     # closes below 4003
    z = engine(ch)["zones"][0]
    assert (z.state, z.why) == ("dead", "close")


def test_wick_below_zone_before_swing_is_fine_and_can_be_the_swing():
    ch = Chart()
    bullish_zone(ch)
    ch.flat(4018, 6)
    ch.walk(4010, 6)
    ch.bar(4010.0, 4011.0, 4001.0, 4005.0)     # red, wick below the zone, closes inside
    ch.bar(4005.0, 4007.0, 4004.0, 4006.5)     # green
    z = engine(ch)["zones"][0]
    assert z.state == "active" and z.swing == 4001.0


def test_resweep_tolerance():
    ch = buy_setup_until_swing()
    ch.bar(4007.8, 4008.0, 4005.95, 4007.0)    # 0.05 below the swing low
    assert engine(ch)["zones"][0].why == "resweep"
    assert engine(ch, sweep_tol=0.10)["zones"][0].state == "active"


def test_first_swing_outside_the_zone_kills_it():
    """Partner's answer 2 (option C): the protected swing must be made in the zone."""
    ch = Chart()
    bullish_zone(ch)
    ch.flat(4018, 6)
    ch.walk(4010, 6)
    ch.bar(4010.0, 4011.0, 4007.5, 4009.0)     # red touch ...
    ch.bar(4009.0, 4011.0, 4008.6, 4010.8)     # green: pair low = 4007.5 -> inside, so make a new case
    assert engine(ch)["zones"][0].swing == 4007.5
    ch2 = Chart()
    bullish_zone(ch2)
    ch2.flat(4018, 6)
    ch2.walk(4010, 6)
    ch2.bar(4010.0, 4011.4, 4008.7, 4010.0)    # doji (breaks the red run)
    ch2.bar(4010.0, 4012.0, 4007.8, 4011.5)    # green touch (no pair: the candle before is a doji)
    ch2.bar(4011.5, 4014.0, 4011.0, 4013.8)    # green
    ch2.bar(4013.8, 4014.2, 4012.0, 4012.5)    # red
    ch2.bar(4012.5, 4014.5, 4012.2, 4014.0)    # green: first pair, low 4012.0 is above the zone
    z = engine(ch2)["zones"][0]
    assert (z.state, z.why) == ("dead", "swing_out")


def test_expiry_off_by_default_and_optional():
    ch = buy_setup_until_swing()
    for _ in range(80):
        ch.bar(4007.8, 4008.4, 4007.2, 4007.8)  # dojis: no colours, no confluence
    assert engine(ch)["zones"][0].state == "active"
    z = engine(ch, expiry=60)["zones"][0]
    assert (z.state, z.why) == ("dead", "expiry")


def test_separate_fvgs_and_merge_of_overlapping_zones():
    ch = Chart()
    ch.candle15(4000, 4003, 3999, 4002)
    ch.candle15(4002, 4012, 4001, 4011)
    ch.candle15(4011, 4020, 4006, 4019)        # FVG [4003, 4006]
    ch.candle15(4019, 4026, 4013, 4025)        # FVG [4012, 4013]: no overlap, separate zone
    zs = [(z.bot, z.top, z.state) for z in engine(ch)["zones"]]
    assert zs == [(4003.0, 4006.0, "untouched"), (4012.0, 4013.0, "untouched")]
    # overlapping untouched same-side zones become one (here two manual zones below price)
    t, o, h, l, c = ch.arrays()
    res = ind.run_engine(t, o, h, l, c, len(t), {}, manual=[(1, 3990.0, 3995.0), (1, 3993.0, 3997.0)])
    live = sorted((z.bot, z.top) for z in res["zones"] if z.state == "untouched")
    assert live == [(3990.0, 3997.0), (4003.0, 4006.0), (4012.0, 4013.0)]


def test_manual_zone_input_parsing():
    assert ind.parse_manual("4010-4015B; 4066-4060s, bad, 1-1B") == [(1, 4010.0, 4015.0), (-1, 4060.0, 4066.0)]


def test_engulfing_with_equal_open_counts():
    ch = buy_setup_until_swing()
    t, o, h, l, c = ch.arrays()
    g, r = ind.colours(o, h, l, c, 0.1)
    # equal open/close edge: green opening exactly at the red close and closing at the red open
    o2 = np.array([10.0, 9.0]); c2 = np.array([9.0, 10.0]); h2 = np.array([10.1, 10.1]); l2 = np.array([8.9, 8.9])
    g2, r2 = ind.colours(o2, h2, l2, c2, 0.1)
    assert g2[1] and r2[0] and o2[1] <= c2[0] and c2[1] >= o2[0]


def test_cisd_uses_latest_run_of_min_length():
    o = [10.0, 9.5, 9.0, 8.6, 9.6, 9.0]
    c = [9.5, 9.0, 8.6, 8.8, 9.0, 10.2]
    h = [max(a, b) + 0.05 for a, b in zip(o, c)]
    l = [min(a, b) - 0.05 for a, b in zip(o, c)]
    g, r = ind.colours(np.array(o), np.array(h), np.array(l), np.array(c), 0.1)
    mb, ms, cb, cs = ind.structure(o, h, l, c, g.tolist(), r.tolist(), len(o), 2)
    assert cb == [False, False, False, False, False, True]   # 10.2 closes above the 3-red run's open 10.0
    mb, ms, cb1, cs = ind.structure(o, h, l, c, g.tolist(), r.tolist(), len(o), 1)
    assert cb1[3] is False and cb1[5] is True


def test_sl_first_when_one_candle_hits_both():
    sig = {"dir": 1, "bar": 0, "entry": 100.0, "sl": 99.0, "tp1": 102.0, "risk": 1.0, "be": None}
    H = [100.0, 102.5]; L = [99.9, 98.5]
    res = ind.simulate(sig, H, L, 2, 0.0, 0.0, True)
    assert res[0] == "sl" and res[2] == pytest.approx(-1.0)
    sig_s = {"dir": -1, "bar": 0, "entry": 100.0, "sl": 101.0, "tp1": 98.0, "risk": 1.0, "be": None}
    res = ind.simulate(sig_s, [100.0, 101.5], [99.0, 97.0], 2, 0.0, 0.0, True)
    assert res[0] == "sl"


def test_costs_in_results():
    sig = {"dir": 1, "bar": 0, "entry": 100.0, "sl": 99.0, "tp1": 102.0, "risk": 1.0, "be": None}
    r, m, R, _ = ind.simulate(sig, [100.0, 102.1], [99.9, 100.5], 2, 0.33, 0.10, True)
    assert r == "tp" and R == pytest.approx((102.0 - 100.43) / 1.0)
    r, m, R, _ = ind.simulate(sig, [100.0, 100.2], [99.9, 98.9], 2, 0.33, 0.10, True)
    assert r == "sl" and R == pytest.approx((99.0 - 0.10 - 100.43) / 1.0)


def test_break_even_moves_stop_after_level_taken():
    sig = {"dir": 1, "bar": 0, "entry": 100.0, "sl": 99.0, "tp1": 102.0, "risk": 1.0, "be": 100.8}
    r, m, R, be_bar = ind.simulate(sig, [100.0, 100.9, 100.5], [99.9, 100.2, 99.95], 3, 0.0, 0.0, True)
    assert be_bar == 1 and r == "be" and R == pytest.approx(0.0)


def test_tp2_is_nearest_untaken_level_beyond_tp1():
    """Weak highs on 1m: 4030 (beyond TP1) and 4040 (further). TP2 must be 4030; a level between entry
    and TP1 (4017) is the break-even level instead."""
    ch = Chart()
    bullish_zone(ch)
    ch.walk(4028, 8)
    ch.bar(4028.0, 4030.0, 4027.0, 4029.8)     # green
    ch.bar(4029.8, 4029.9, 4026.9, 4027.2)     # red -> weak high 4030.0
    ch.bar(4027.2, 4029.0, 4025.6, 4025.8)
    ch.walk(4016, 8)
    ch.bar(4016.0, 4017.0, 4015.0, 4016.8)     # green
    ch.bar(4016.8, 4016.9, 4014.0, 4014.2)     # red -> weak high 4017.0
    ch.walk(4011, 4)
    assert ch.fvgs(44) == []                   # no 1m FVGs: only the two weak highs are levels
    t, o, h, l, c = ch.arrays()
    j = len(t) - 1
    tfc = ind.build_htf(t, o, h, l, c, len(t), 60)
    g, r = ind.colours(tfc["o"], tfc["h"], tfc["l"], tfc["c"], 0.1)
    tfc.update(g=g.tolist(), r=r.tolist(), avail_l=tfc["avail"].tolist(), first_l=tfc["first"].tolist(),
               h=tfc["h"].tolist(), l=tfc["l"].tolist())
    tp2, be = ind._targets(1, 4011.0, 4025.0, j, tfc, h, l, c, 4320)
    assert tp2 == 4030.0
    assert be == 4017.0
    tp2b, _ = ind._targets(1, 4011.0, 4045.0, j, tfc, h, l, c, 4320)
    assert tp2b is None                        # nothing beyond 4045: no TP2
