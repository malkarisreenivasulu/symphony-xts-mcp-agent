"""Deterministic closed-bar studies; no predictions or order generation."""

from __future__ import annotations

import math
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from .models import SECONDS, TrendRequest

IST = ZoneInfo("Asia/Kolkata")


def smooth(values, period, *, alpha=None):
    out = [None] * len(values)
    if len(values) >= period:
        average = sum(values[:period]) / period
        out[period - 1] = average
        for i in range(period, len(values)):
            average += (alpha if alpha is not None else 1 / period) * (values[i] - average)
            out[i] = average
    return out


def moving_average(values, period, kind):
    if kind == "ema":
        return smooth(values, period, alpha=2 / (period + 1))
    return [None if i + 1 < period else sum(values[i - period + 1 : i + 1]) / period for i in range(len(values))]


def analyze(request: TrendRequest, now: datetime | None = None):
    now = now or datetime.now(timezone.utc)
    warnings = ["Descriptive trend context, not a probability, investment recommendation or execution signal."]
    bars = [
        b.model_dump()
        for b in request.bars
        if b.time < now.timestamp()
        and (
            datetime.fromtimestamp(b.time, IST).date() < now.astimezone(IST).date()
            if request.interval == "1d"
            else b.time + SECONDS[request.interval] <= now.timestamp()
        )
    ]
    if len(bars) < len(request.bars):
        warnings.append("Forming/future candles excluded. Daily candles are confirmed only after the IST date ends.")
    if not bars:
        return dict(bars=[], series={}, latest={}, trend={"state": "insufficient_data"}, warnings=warnings)
    closes = [b["close"] for b in bars]
    tr, positive, negative, gains, losses = [], [], [], [], []
    for previous, b in zip(bars, bars[1:]):
        tr.append(max(b["high"] - b["low"], abs(b["high"] - previous["close"]), abs(b["low"] - previous["close"])))
        up, down = b["high"] - previous["high"], previous["low"] - b["low"]
        positive.append(up if up > down and up > 0 else 0)
        negative.append(down if down > up and down > 0 else 0)
        gains.append(max(b["close"] - previous["close"], 0))
        losses.append(max(previous["close"] - b["close"], 0))
    period = request.adx_period
    atr, up, down = (smooth(v, period) for v in (tr, positive, negative))
    plus, minus, dx = [None], [None], []
    for total, p, m in zip(atr, up, down):
        if total is None:
            plus.append(None)
            minus.append(None)
        else:
            p, m = (100 * p / total, 100 * m / total) if total else (0.0, 0.0)
            plus.append(p)
            minus.append(m)
            dx.append(100 * abs(p - m) / (p + m) if p + m else 0.0)
    adx = [None] * min(period, len(bars)) + smooth(dx, period)
    avg_gain, avg_loss = (smooth(v, request.rsi_period) for v in (gains, losses))
    rsi = [None] + [
        None
        if gain is None
        else 50.0
        if not gain and not loss
        else 100.0
        if not loss
        else 100 - 100 / (1 + gain / loss)
        for gain, loss in zip(avg_gain, avg_loss)
    ]
    # Supertrend ATR includes the first candle's high-low, Wilder seeded.
    st_atr = smooth([bars[0]["high"] - bars[0]["low"]] + tr, request.supertrend_period)
    supertrend, direction = [None] * len(bars), [None] * len(bars)
    upper = lower = previous_st = None
    for i, b in enumerate(bars):
        if st_atr[i] is None:
            continue
        middle = (b["high"] + b["low"]) / 2
        basic_up, basic_down = (
            middle + request.supertrend_multiplier * st_atr[i],
            middle - request.supertrend_multiplier * st_atr[i],
        )
        if upper is None:
            upper, lower, previous_st = basic_up, basic_down, basic_up
            direction[i], supertrend[i] = -1, upper
            continue
        old_upper = upper
        upper = basic_up if basic_up < upper or bars[i - 1]["close"] > upper else upper
        lower = basic_down if basic_down > lower or bars[i - 1]["close"] < lower else lower
        bullish = b["close"] > upper if previous_st == old_upper else b["close"] >= lower
        previous_st = lower if bullish else upper
        supertrend[i], direction[i] = previous_st, 1 if bullish else -1
    vwap = [None] * len(bars)
    if request.interval == "1d" or any(b["volume"] is None for b in bars):
        warnings.append("Session VWAP unavailable for daily candles or missing per-bar traded volume.")
    else:
        day, quantity, value = None, 0.0, 0.0
        for i, b in enumerate(bars):
            session = datetime.fromtimestamp(b["time"], IST).date()
            if day != session:
                day, quantity, value = session, 0.0, 0.0
            quantity += b["volume"]
            value += (b["high"] + b["low"] + b["close"]) / 3 * b["volume"]
            vwap[i] = value / quantity if quantity else None
        warnings.append(
            "VWAP is a candle-based approximation over supplied session coverage, reset by IST date; not exact trade-turnover VWAP."
        )
    raw = dict(
        ma_fast=moving_average(closes, request.ma_fast, request.ma_type),
        ma_slow=moving_average(closes, request.ma_slow, request.ma_type),
        rsi=rsi,
        adx=adx,
        di_plus=plus,
        di_minus=minus,
        supertrend=supertrend,
        supertrend_direction=direction,
        vwap=vwap,
    )
    series = {
        k: [round(v, 6) if v is not None and math.isfinite(v) else None for v in values] for k, values in raw.items()
    }
    latest = {k: v[-1] for k, v in series.items()}
    checks = {}
    state = "insufficient_data"
    if all(
        latest[k] is not None
        for k in ("ma_fast", "ma_slow", "rsi", "adx", "di_plus", "di_minus", "supertrend_direction")
    ):
        checks = dict(
            ma="bullish"
            if closes[-1] > latest["ma_fast"] > latest["ma_slow"]
            else "bearish"
            if closes[-1] < latest["ma_fast"] < latest["ma_slow"]
            else "neutral",
            dmi="bullish"
            if latest["di_plus"] > latest["di_minus"]
            else "bearish"
            if latest["di_minus"] > latest["di_plus"]
            else "neutral",
            rsi="bullish" if latest["rsi"] >= 55 else "bearish" if latest["rsi"] <= 45 else "neutral",
            supertrend="bullish" if latest["supertrend_direction"] > 0 else "bearish",
        )
        if latest["vwap"] is not None:
            checks["vwap"] = (
                "bullish" if closes[-1] > latest["vwap"] else "bearish" if closes[-1] < latest["vwap"] else "neutral"
            )
        state = (
            "ranging"
            if latest["adx"] < request.adx_threshold
            else "bullish"
            if all(v == "bullish" for v in checks.values())
            else "bearish"
            if all(v == "bearish" for v in checks.values())
            else "mixed"
        )
    else:
        warnings.append("Insufficient warm-up history for all trend studies.")
    if latest["rsi"] is not None and (latest["rsi"] >= 70 or latest["rsi"] <= 30):
        warnings.append("RSI is extended; extension can persist and does not forecast a reversal.")
    aged = now.timestamp() - bars[-1]["time"] > (
        4 * 86400 if request.interval == "1d" else max(900, 3 * SECONDS[request.interval])
    )
    if aged:
        warnings.append("Aged history relative to the wall clock; market closures can also trigger this warning.")
    return dict(
        bars=bars,
        series=series,
        latest=latest,
        trend=dict(state=state, checks=checks, adx_threshold=request.adx_threshold),
        data_quality=dict(aged=aged, completed_bars=len(bars)),
        warnings=warnings,
    )
