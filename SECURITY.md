# Security and privacy

This package exposes a fixed set of read-only broker endpoints. No order, cancel,
modify, conversion, square-off, login, logout or arbitrary HTTP tool is registered.
The account's broker API token itself may still have trading authority: this tool's
read-only boundary does not change permissions granted by the broker.

Keep your own credentials in the private per-user file or process environment.
Never paste tokens or API secrets into chat, issues, screenshots or client JSON.
Secret prompts are hidden. On POSIX the config writer sets mode 0600; on Windows
restrict the user profile folder using normal account ACLs. Environment variables
override matching file fields. There is no project `.env` discovery.

TLS certificate verification stays enabled; redirects are not followed. Broker
URLs are operator configuration, not MCP tool arguments. There is no public proxy,
shared session, or hosted multi-user service. The optional HTTP MCP and chart bind
only to 127.0.0.1; do not expose them directly to the internet.

Common contact, account and credential fields are redacted recursively, including
configured tokens echoed in strings. This is not a full PII classifier. Balances,
positions, holdings, orders and trades requested through MCP are still private
financial information processed by your selected AI client/provider. Local hosting
does not mean requested account results stay entirely offline.

Report vulnerabilities privately using the GitHub repository's private reporting
feature if available, or contact the maintainer through their GitHub profile.
Do not attach credentials or raw private account payloads to public issues.
