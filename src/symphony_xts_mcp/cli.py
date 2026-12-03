"""Local commands: secrets are accepted only in hidden terminal prompts."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from pathlib import Path

from . import __version__
from .config import Config, ConfigError, default_path, load, save
from .service import Service


def main():
    parser = argparse.ArgumentParser(description="Independent read-only Symphony XTS MCP Agent")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--config", type=Path, help="Private local credentials file; never an MCP tool argument")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("configure", help="Save your broker endpoints and existing tokens with hidden token input")
    doctor = sub.add_parser("doctor", help="Offline configuration check; --online performs bounded reads")
    doctor.add_argument("--online", action="store_true")
    client = sub.add_parser("client-config", help="Print local MCP launch JSON without credentials")
    client.add_argument("client", choices=["claude", "vscode"])
    serve = sub.add_parser("serve", help="Start stdio MCP (default) or loopback-only Streamable HTTP")
    serve.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    serve.add_argument("--port", type=int, default=8768)
    chart = sub.add_parser("chart", help="Start the optional loopback chart workspace")
    chart.add_argument("--port", type=int, default=8767)
    args = parser.parse_args()
    path = args.config or Path(os.environ.get("XTS_MCP_CONFIG", default_path()))
    service = Service(loader=lambda: load(path))
    try:
        if args.command == "configure":
            old = load(path)
            print(
                "Use broker-issued full base URLs, including /interactive (or /1interactive) and /apimarketdata (or /apibinarymarketdata)."
            )
            print(
                "Paste existing session tokens from your broker. This command never logs in or invalidates a session. Leave blank to retain an existing value."
            )
            values = {}
            for key, label in [
                ("marketdata_url", "Marketdata HTTPS base URL"),
                ("marketdata_token", "Marketdata session token"),
                ("interactive_url", "Interactive HTTPS base URL (optional)"),
                ("interactive_token", "Interactive session token (optional)"),
                ("client_id", "Own client ID, if required (optional)"),
            ]:
                value = (
                    getpass.getpass(label + ": ")
                    if key.endswith("_token") or key == "client_id"
                    else input(label + ": ")
                )
                values[key] = value.strip() or getattr(old, key)
            print("Saved private settings:", save(Config(**values), path))
        elif args.command == "doctor":
            result = service.status()
            if args.online and result["ok"]:
                result["online"] = {}
                flags = result["data"]
                if not flags["marketdata_configured"] and not flags["interactive_configured"]:
                    result["online"]["configuration"] = {
                        "ok": False,
                        "error": "NOT_CONFIGURED",
                        "message": "No configured service to check.",
                    }
                if flags["marketdata_configured"]:
                    probe = service.search("NIFTY", 1)
                    result["online"]["marketdata"] = {k: v for k, v in probe.items() if k != "data"}
                if flags["interactive_configured"]:
                    probe = service.account("profile")
                    result["online"]["interactive"] = {k: v for k, v in probe.items() if k != "data"}
            print(json.dumps(result, indent=2))
            if not result["ok"] or any(not v.get("ok", False) for v in result.get("online", {}).values()):
                raise SystemExit(1)
        elif args.command == "client-config":
            launch = {
                "command": sys.executable,
                "args": ["-m", "symphony_xts_mcp", "--config", str(path.resolve()), "serve"],
            }
            if args.client == "vscode":
                launch["type"] = "stdio"
            print(
                json.dumps({"mcpServers" if args.client == "claude" else "servers": {"symphony-xts": launch}}, indent=2)
            )
        elif args.command == "serve":
            if not 1024 <= args.port <= 65535:
                raise ConfigError("Choose an unprivileged port between 1024 and 65535.")
            from .server import create_server

            create_server(service, args.port).run(transport=args.transport)
        elif args.command == "chart":
            if not 1024 <= args.port <= 65535:
                raise ConfigError("Choose an unprivileged port between 1024 and 65535.")
            import uvicorn

            from .chart import create_app

            print(f"Local chart: http://127.0.0.1:{args.port}/charts", flush=True)
            uvicorn.run(create_app(service), host="127.0.0.1", port=args.port, log_level="warning", access_log=False)
    except (ConfigError, OSError):
        print(
            "Configuration or local file error. Check settings, file permissions and the selected port.",
            file=sys.stderr,
        )
        raise SystemExit(1) from None
    except (EOFError, KeyboardInterrupt):
        print("Cancelled.", file=sys.stderr)
        raise SystemExit(130) from None
