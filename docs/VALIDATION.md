# Validation boundaries

The automated suite uses synthetic credentials and `httpx.MockTransport`. It covers
separate session routing; the fixed read-only request inventory; redaction; expired
sessions; rate limits; malformed HTML/JSON and success envelopes; strict instruments
and OHLCV; UTC-to-IST parameters; hand-worked Wilder ADX; up/down/flat trends; RSI,
VWAP reset/missing volume; warm-up, completed-bar and causal-prefix behavior.

All twelve tools are exercised through an MCP client/server session with mocked
broker responses, including invalid arguments and a nonexistent order tool. A real
stdio subprocess verifies generated launch configuration. The wheel smoke test
installs in a clean virtual environment outside the checkout, launches both generated
client configurations, checks the twelve tools/three prompts, and checks packaged
chart assets. CI targets Windows/macOS/Linux and Python 3.11/3.12/3.13; consult its
actual result before claiming an OS/version combination passed.

These checks do not establish every broker's login flow, API entitlement, private
production schema, timestamp/price units, rate capacity, market-data completeness,
Socket.IO connectivity or a particular AI client's GUI. They do not validate a
profitable strategy. A local `doctor --online` check can establish only the small
reads it actually performs with that user's session.

Source secret scanning is heuristic, not proof of absence. Release wheel and source
archives must also be inspected before publication. No maintainer sessions are
included in source, tests, build artifacts or release assets.

## Release preparation, 2026-12-03

- Local Python 3.12: 40 tests passed, including protocol and CLI negative paths.
- Fresh-wheel install/stdio/client-config smoke passed outside the checkout.
- Dependency audit reported no known vulnerabilities in resolved dependencies.
- Desktop and 390px mobile chart checks passed using synthetic broker responses:
  no startup broker calls, completed-candle plots, separate quotes, bounded auto
  refresh start/stop, study picker, and retaining the chart after session errors.
  No browser JavaScript errors or external asset requests were observed.
- Real broker checks could not run because the existing local session publisher
  did not supply usable sessions to the validation process. No login was attempted.
  Real-broker compatibility remains unverified for this release.
