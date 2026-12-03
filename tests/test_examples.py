"""The partner's six chart examples: 1, 2, 3, 5 must signal; 4 and 6 must not."""
import pytest

import indicator as ind
import scenarios as sc
from sandbox import run_script


def run(fn, **cfg):
    ch, info = fn()
    t, o, h, l, c = ch.arrays()
    if fn is sc.example5:
        cfg.setdefault("tp2_tf", 1)        # the photo's draw on liquidity is a 1m level
    res = ind.run_engine(t, o, h, l, c, len(t), cfg)
    zone = next(z for z in res["zones"] if (z.bot, z.top) == info["zone"])
    return ch, info, res, zone


@pytest.mark.parametrize("fn", [sc.example1, sc.example2, sc.example3, sc.example5], ids=lambda f: f.__name__)
def test_valid_examples_signal(fn):
    ch, info, res, zone = run(fn)
    assert zone.state == "signal", (zone.state, zone.why)
    sig = res["signals"][zone.signal]
    assert sig["bar"] == info["signal"]
    assert sig["dir"] == info["dir"]
    assert info["needs"] <= set(sig["types"]), sig["types"]
    assert sig["entry"] == ch.rows[info["signal"]][3]            # entry = close of the confirming candle
    if info["dir"] > 0:
        assert sig["sl"] == pytest.approx(zone.swing - 0.33)
        assert zone.bot - 1 <= zone.swing <= zone.top          # protected swing made inside the zone
    else:
        assert sig["sl"] == pytest.approx(zone.swing + 0.33)
        assert zone.bot <= zone.swing
    assert sig["tp1"] == pytest.approx(sig["entry"] + info["dir"] * 2 * sig["risk"])
    assert len(res["signals"]) == 1


@pytest.mark.parametrize("fn", [sc.example4, sc.example6], ids=lambda f: f.__name__)
def test_invalid_examples_do_not_signal(fn):
    ch, info, res, zone = run(fn)
    assert res["signals"] == []
    assert zone.state == "dead"


def test_example1_swing_and_touch():
    ch, info, res, zone = run(sc.example1)
    assert zone.touch == info["touch"]          # the doji is the touch, and is neither colour
    assert zone.swing == 4006.5                 # lower of the red / green pair


def test_example2_wick_outside_zone_is_the_swing():
    ch, info, res, zone = run(sc.example2)
    assert zone.swing == 4041.0                 # wick above the zone, candle closed back inside
    assert res["signals"][0]["sl"] == pytest.approx(4041.33)


def test_example3_touch_candle_completes_the_pair():
    ch, info, res, zone = run(sc.example3)
    assert zone.sc == info["touch"] and zone.swing == 4032.2


def test_example4_killed_by_resweep_after_one_confluence():
    ch, info, res, zone = run(sc.example4)
    assert zone.why == "resweep" and zone.end == info["sweep"]
    assert set(zone.conf) == {"STR"}            # MSS (and CISD on the same candle) count as one
    waits = [e for e in res["events"] if e[1] == "wait"]
    assert [e[0] for e in waits] == [info["mss"]]


def test_example5_choppy_wait_then_signal_then_break_even():
    ch, info, res, zone = run(sc.example5)
    kinds = {(e[0], e[1]) for e in res["events"]}
    assert (info["struct"], "wait") in kinds
    sig = res["signals"][0]
    assert sig["be"] == 4019.8
    assert sig["be_bar"] == info["be"]
    assert sig["result"] == "tp"


def test_example6_far_side_close_kills():
    ch, info, res, zone = run(sc.example6)
    assert zone.why == "close" and zone.end == info["close_out"]


def test_alerts_through_the_sandbox():
    """BUY NOW / WAIT / SET BE alerts fire on the last closed candle, through the site-like sandbox."""
    ch, info = sc.example5()
    t, o, h, l, c = ch.arrays()
    params = {"tp2_tf": 1}

    def alerts_at(bar):           # bar = last closed candle; one forming candle after it
        k = bar + 2
        _, alerts, _ = run_script(t[:k], o[:k], h[:k], l[:k], c[:k], params, now=t[k - 1] + 30)
        return alerts

    wait = alerts_at(info["struct"])
    assert [a["stage"] for a in wait] == ["WAIT SELL"]
    assert wait[0]["note"].startswith("Waiting for confirmation on Sell Setup")
    now = alerts_at(info["signal"])
    assert [a["stage"] for a in now] == ["SELL NOW"]
    a = now[0]
    assert a["entry"] == 4022.5 and a["sl"] == pytest.approx(4039.33) and a["tp"] == pytest.approx(3988.84)
    assert "TP2" in a["note"]
    be = alerts_at(info["be"])
    assert [x["stage"] for x in be] == ["SET BE"]
    assert alerts_at(info["signal"] - 1) == []
