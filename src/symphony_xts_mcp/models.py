from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Segment = Literal[1, 2, 3, 4, 11, 12, 13, 21, 51]
Interval = Literal["1m", "5m", "15m", "30m", "1h", "1d"]
SECONDS = {"1m": 60, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "1d": 86400}


class Instrument(BaseModel):
    model_config = ConfigDict(extra="forbid")
    exchangeSegment: Segment
    exchangeInstrumentID: int = Field(gt=0, le=2147483647, strict=True)


class Bar(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    time: int = Field(ge=0, le=4102444800, strict=True)
    open: float = Field(gt=0)
    high: float = Field(gt=0)
    low: float = Field(gt=0)
    close: float = Field(gt=0)
    volume: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def ohlc(self):
        if self.high < max(self.open, self.close) or self.low > min(self.open, self.close) or self.low > self.high:
            raise ValueError("Invalid candle OHLC range.")
        return self


class TrendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    bars: list[Bar] = Field(min_length=1, max_length=10000)
    interval: Interval = "1d"
    adx_period: int = Field(default=14, ge=2, le=100)
    adx_threshold: float = Field(default=25, ge=10, le=60)
    rsi_period: int = Field(default=14, ge=2, le=100)
    ma_fast: int = Field(default=20, ge=2, le=200)
    ma_slow: int = Field(default=50, ge=3, le=500)
    ma_type: Literal["ema", "sma"] = "ema"
    supertrend_period: int = Field(default=10, ge=2, le=100)
    supertrend_multiplier: float = Field(default=3, ge=0.5, le=10)

    @model_validator(mode="after")
    def sequence(self):
        if self.ma_fast >= self.ma_slow:
            raise ValueError("Fast MA must be shorter than slow MA.")
        if any(a.time >= b.time for a, b in zip(self.bars, self.bars[1:])):
            raise ValueError("Use unique, ascending UTC-second timestamps.")
        return self
