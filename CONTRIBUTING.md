# Contributing

Use Python 3.11+ and a separate virtual environment. Install `python -m pip install -e '.[dev]'`.
Run `python -m pytest -q`, `python -m ruff check .`, `python scripts/scan_secrets.py`,
`python -m build`, and `python scripts/smoke_install.py dist/<wheel>.whl`.

Use synthetic HTTP responses and credentials in tests. Never commit `.env`, session
files, account data, private network addresses or developer keys. Preserve the
read-only tool inventory. New broker response variants need fixtures and negative
schema tests. Broker compatibility claims need evidence and a scope statement.
