# Trend studies and browser charts

Default studies use a small pure-Python implementation without pandas/numpy.
Calculations are independent of KuberaOS's decision engines. This standalone package
uses explicit SMA seeds and Wilder smoothing; it is not a claim of identical
seed/convention behavior to every broker, KuberaOS or optional library study.

- EMA: initial period-length SMA, then alpha 2/(period+1). SMA is available in
  `xts_analyze_candles` using `ma_type: "sma"`.
- RSI: Wilder average gain/loss over actual close transitions; first result at bar
  index `period`. Flat input yields 50, all gains 100, all losses 0.
- DMI/ADX: Wilder TR/+DM/−DM, first DI at index `period`, first ADX at
  `2*period-1`. ADX measures strength; +DI/−DI provide direction. Flat strength is 0.
- Supertrend: Wilder ATR seeded with first-bar high-low, period 10, multiplier 3;
  initial direction bearish. Bands persist until price invalidates the prior band.
- VWAP: cumulative candle typical price × per-bar volume / volume, reset at the IST
  date boundary. Missing volume or daily bars disables it; zero volume stays missing
  until positive cumulative volume appears. This is a candle approximation and
  partial coverage yields partial VWAP. Overnight session calendars are not handled.

All plotted default arrays and the trend summary come from the same calculation.
No trend label is emitted before all required studies warm up. ADX <25 is `ranging`.
Otherwise bullish requires close > fast MA > slow MA, +DI > −DI, RSI >=55,
upward Supertrend and close > available VWAP; bearish reverses alignment with RSI
<=45. Other strong-ADX combinations are `mixed`. RSI >=70 or <=30 adds an extension
warning, not a reversal call. These lagging heuristics are not performance claims.

Current intraday bars are excluded until timestamp + interval is in the past.
Daily bars are excluded for the current IST date, conservatively accommodating
late commodity sessions. Timestamps are assumed to identify candle opens. The
broker must use the documented UTC epoch and per-candle volume conventions.

Aged-history flags use four days daily or max(three intervals,15 minutes) intraday;
this is a wall-clock heuristic, not an exchange-calendar or trading-status check.
The package cannot prove absence of missing ticks or recover a complete session.

The localhost chart refreshes quotes every 5 seconds and candles every 30 seconds
only after Start auto refresh, while the tab is visible. Calls do not overlap.
A 429 stops auto refresh; other failures retain prior data with an error. The
quote card shows receipt time and no verified-freshness claim. No synthetic forming
candle is constructed and no Socket.IO/TBT adapter is active in this release.
Broker history limits may be shorter than the requested window; verify coverage.
