from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from symphony_xts_mcp.models import TrendRequest
from symphony_xts_mcp.trend import IST, analyze

NOW = datetime(2026, 12, 3, 12, tzinfo=timezone.utc)


def bars(count=100, slope=1):
    start = datetime(2026, 5, 1, tzinfo=IST)
    return [
        dict(
            time=int((start + timedelta(days=i)).timestamp()),
            open=500 + i * slope,
            high=501 + i * slope,
            low=499 + i * slope,
            close=500 + i * slope,
            volume=100,
        )
        for i in range(count)
    ]


@pytest.mark.parametrize(
    "slope,state,adx,rsi", [(1, "bullish", 100, 100), (-1, "bearish", 100, 0), (0, "ranging", 0, 50)]
)
def test_direction_strength_and_flat_cases(slope, state, adx, rsi):
    result = analyze(TrendRequest(bars=bars(slope=slope)), NOW)
    assert result["trend"]["state"] == state
    assert result["latest"]["adx"] == adx
    assert result["latest"]["rsi"] == rsi
    assert result["data_quality"]["aged"]
    assert all(len(values) == 100 for values in result["series"].values())


def test_wilder_adx_hand_worked_reference():
    rows = [
        dict(time=1700000000 + i * 300, open=h - 1, high=h, low=h - 2, close=h - 1, volume=100)
        for i, h in enumerate([11, 12, 13, 12, 11])
    ]
    result = analyze(TrendRequest(bars=rows, interval="5m", adx_period=2), NOW)
    assert result["series"]["adx"] == [None, None, None, 50, 50]
    assert result["series"]["di_plus"][2:] == [50, 25, 12.5]
    assert result["series"]["di_minus"][2:] == [0, 25, 37.5]


def test_warmup_and_prefix_causality():
    for n in (1, 10, 27, 50):
        result = analyze(TrendRequest(bars=bars(n)), NOW)
        assert result["trend"]["state"] == "insufficient_data" if n < 50 else result["trend"]["state"] == "bullish"
    a = analyze(TrendRequest(bars=bars(99)), NOW)
    b = analyze(TrendRequest(bars=bars(100)), NOW)
    for key in a["series"]:
        assert a["series"][key] == b["series"][key][:-1]


def test_daily_and_intraday_forming_bars_excluded():
    row = dict(time=int(NOW.timestamp()), open=100, high=100, low=100, close=100, volume=1)
    assert analyze(TrendRequest(bars=[row], interval="5m"), NOW)["bars"] == []
    day = dict(row, time=int(datetime(2026, 12, 3, tzinfo=IST).timestamp()))
    assert analyze(TrendRequest(bars=[day]), NOW)["bars"] == []


def test_ist_vwap_reset_zero_and_missing_volume():
    stamps = ["2026-12-01T23:58:00+05:30", "2026-12-01T23:59:00+05:30", "2026-12-02T00:00:00+05:30"]
    rows = [
        dict(time=int(datetime.fromisoformat(t).timestamp()), open=p, high=p, low=p, close=p, volume=v)
        for t, p, v in zip(stamps, [10, 20, 30], [0, 100, 100])
    ]
    assert analyze(TrendRequest(bars=rows, interval="1m"), NOW)["series"]["vwap"] == [None, 20, 30]
    del rows[0]["volume"]
    assert analyze(TrendRequest(bars=rows, interval="1m"), NOW)["series"]["vwap"] == [None] * 3


def test_invalid_order_finite_ohlc_and_settings():
    for rows in ([bars(1)[0]] * 2, list(reversed(bars(2)))):
        with pytest.raises(ValidationError):
            TrendRequest(bars=rows)
    with pytest.raises(ValidationError):
        TrendRequest(bars=[bars(1)[0] | {"volume": float("inf")}])
    with pytest.raises(ValidationError):
        TrendRequest(bars=bars(), ma_fast=50, ma_slow=20)
