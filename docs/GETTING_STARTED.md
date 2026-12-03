# Setup and deployment model

This is a per-user local deployment distributed through GitHub releases, not a
shared hosted brokerage service. Each user installs their own copy and credentials.
The companion ProTrade project is separate: its sessions and APIs are not XTS sessions.

1. Get API access from your XTS broker and the exact HTTPS endpoint prefixes.
2. Create Marketdata and/or Interactive sessions through the broker-approved flow.
   Use only your own account's sessions; the two token types are not interchangeable.
3. Install the tagged package in a fresh Python virtual environment as in the README.
4. Run `python -m symphony_xts_mcp configure`; paste tokens in hidden prompts.
5. Run `python -m symphony_xts_mcp doctor` for offline status flags.
6. Optionally run `python -m symphony_xts_mcp doctor --online`. It makes a small
   instrument search and/or profile read for configured services, printing only
   check status rather than your account payload.
7. Generate the client JSON with `client-config claude` or `client-config vscode`.
   It references this installation's Python, so keep its environment/folder in place.
8. Start `python -m symphony_xts_mcp chart` separately for browser charts.

Default private file: `~/.config/symphony-xts-mcp/credentials.json`, or on Windows
`%APPDATA%\symphony-xts-mcp\credentials.json`. A terminal `--config PATH` option or
`XTS_MCP_CONFIG` environment variable selects another file. File contents are not
MCP arguments. Settings are reloaded on each broker operation, so an external
publisher may update the private session file atomically without restarting MCP.

Supported environment overrides: `XTS_MARKETDATA_URL`, `XTS_MARKETDATA_TOKEN`,
`XTS_INTERACTIVE_URL`, `XTS_INTERACTIVE_TOKEN`, `XTS_CLIENT_ID`. These override their
matching file fields; unset stale overrides after rotating file-based sessions.
No project `.env` file is loaded and no Redis/keyring is required.

If your broker gives only HTTP endpoints, self-signed TLS, binary-only payloads or
an unsupported authorization variant, this preview needs a tested adapter. It does
not disable TLS checks, change network rules or discover alternate login flows.
Use isolated app sessions if the broker allows them: a new broker login can replace
an existing session. This package never creates or logs out a session itself.
