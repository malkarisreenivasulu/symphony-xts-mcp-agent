# MCP tools and response shapes

All twelve tools have read-only, non-destructive MCP annotations. No credentials,
URLs, config paths or generic HTTP operations are model-controlled tool arguments.

| Tool | Purpose |
| --- | --- |
| `xts_status` | Offline configuration flags |
| `xts_profile` | Profile with common private identifiers/contact fields redacted |
| `xts_balance` | Read balances |
| `xts_holdings` | Read all holdings |
| `xts_positions` | DayWise or NetWise positions |
| `xts_order_book` | Existing order book only |
| `xts_trade_book` | Existing fills only |
| `xts_search_instruments` | Query text and up to 50 results |
| `xts_quotes` | Up to 50 `{exchangeSegment, exchangeInstrumentID}` instruments; message code 1501 or 1502 |
| `xts_historical_candles` | Segment, instrument ID, from/to UTC epoch seconds and timeframe |
| `xts_analyze_candles` | Offline `request` with ordered OHLCV `bars`, timeframe and study settings |
| `xts_trend_review` | Broker candles followed by the shared closed-bar trend calculation |

Prompts: `trend_review`, `portfolio_review`, `data_quality_review`.

Successful broker reads: `{ok: true, fetched_at: <UTC receipt time>, data: ...}`.
Failures: `{ok: false, error: <stable local code>, message: <credential-free explanation>}`.
Protocol schema failures use MCP's normal error result. Offline analysis returns
`{ok: true, data: ...}`; it does not invent a broker timestamp.

Supported segments: NSE 1/2/3/4, BSE 11/12/13, NCDEX 21, MCX 51, subject to broker
support. The chart selector offers the most common subset. Instrument IDs are
broker reference IDs, not Kite tokens or universal symbols. Confirm the current
contract's segment, expiry and broker master mapping.

History intervals: 1m, 5m, 15m, 30m, 1h, 1d. XTS compression values are 60, 300,
900, 1800, 3600 and D. The broker receives English-month IST date strings. The
normalized candle contract uses UTC epoch seconds, positive finite OHLC and
nonnegative per-bar volume. OI fields are not returned in normalized candles in
this preview. Duplicate/out-of-order or out-of-request-range timestamps fail
explicitly instead of being silently corrected.

Quote fields remain broker-native. In particular, receipt time is not the age of
an exchange quote, provider price units are not automatically rescaled and
exchange timestamps are not silently converted using a guessed epoch.
