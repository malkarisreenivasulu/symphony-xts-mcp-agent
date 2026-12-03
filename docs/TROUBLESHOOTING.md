# Troubleshooting

- `NOT_CONFIGURED`: run configure in your local terminal. Marketdata and Interactive
  are independent; configure only what you intend to use.
- `SESSION_OR_PERMISSION`: renew your own token using your broker-approved process,
  check entitlement and update the private file or environment override. No automatic
  login/retry is sent.
- `HTTP_ERROR`: verify the exact broker prefix, such as interactive vs 1interactive
  or apimarketdata vs apibinarymarketdata. Redirects are not followed.
- `CONNECTION_OR_FORMAT`: check HTTPS connectivity and the broker's certificate/JSON
  API availability. Broker HTML login pages are errors, not empty success responses.
- `BROKER_RESPONSE` / schema errors: broker variants may differ from documented XTS.
  Report a sanitized response structure without secrets or private account data.
- `TIMESTAMP_MISMATCH`: returned history timestamps do not match the requested UTC
  range. Verify your broker's convention before adding a tested conversion adapter.
- `RATE_LIMITED`: wait and reduce instruments/tabs/call frequency. Chart auto refresh
  stops on this response. Broker rate limits are not increased by this package.
- No trend or VWAP: load enough completed candles; volume must be per candle. Daily
  candles do not supply intraday session VWAP. No synthetic data fills missing history.
- Client does not start: regenerate client-config using the installed environment's
  Python and preserve that installation path. Test `doctor` first. Do not add tokens
  to the client JSON.
- No browser connection: keep the `chart` command running and open its printed
  loopback URL. Change its unprivileged port if occupied. Ctrl+C stops your process.
