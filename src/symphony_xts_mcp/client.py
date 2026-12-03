"""Fixed read-only XTS routes. No login, logout, order mutations or generic HTTP tool."""

from __future__ import annotations

import json

import httpx

from .config import Config

ROUTES = {
    "profile": ("interactive", "GET", "/user/profile"),
    "balance": ("interactive", "GET", "/user/balance"),
    "holdings": ("interactive", "GET", "/portfolio/holdings"),
    "positions": ("interactive", "GET", "/portfolio/positions"),
    "orders": ("interactive", "GET", "/orders"),
    "trades": ("interactive", "GET", "/orders/trades"),
    "search": ("marketdata", "GET", "/search/instruments"),
    "instruments": ("marketdata", "POST", "/search/instrumentsbyid"),
    "quotes": ("marketdata", "POST", "/instruments/quotes"),
    "ohlc": ("marketdata", "GET", "/instruments/ohlc"),
    "indexes": ("marketdata", "GET", "/instruments/indexlist"),
}


class BrokerError(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class Client:
    def __init__(self, config: Config, transport: httpx.BaseTransport | None = None):
        self.config, self.transport = config, transport

    def read(self, operation: str, *, params: dict | None = None, payload: dict | None = None):
        if operation not in ROUTES:
            raise BrokerError("UNSUPPORTED", "Only the documented read operations are supported.")
        service, method, path = ROUTES[operation]
        base, token = getattr(self.config, service + "_url"), getattr(self.config, service + "_token")
        if not base or not token:
            raise BrokerError(
                "NOT_CONFIGURED", f"Configure your {service} base URL and existing session in your terminal."
            )
        try:
            with httpx.Client(timeout=10, follow_redirects=False, transport=self.transport) as client:
                with client.stream(
                    method, base.rstrip("/") + path, headers={"Authorization": token}, params=params, json=payload
                ) as response:
                    if response.status_code in (401, 403):
                        raise BrokerError(
                            "SESSION_OR_PERMISSION", "Session expired or API access denied; renew through your broker."
                        )
                    if response.status_code == 429:
                        raise BrokerError(
                            "RATE_LIMITED",
                            "Broker rate limit reached. Wait before retrying; no automatic retry was sent.",
                        )
                    if not 200 <= response.status_code < 300:
                        raise BrokerError("HTTP_ERROR", f"Broker request failed (HTTP {response.status_code}).")
                    content = bytearray()
                    for chunk in response.iter_bytes():
                        content.extend(chunk)
                        if len(content) > 8 * 1024 * 1024:
                            raise BrokerError(
                                "RESPONSE_TOO_LARGE", "Broker response exceeded 8 MB; narrow the request."
                            )
                    body = json.loads(content)
        except (httpx.HTTPError, ValueError, UnicodeError):
            raise BrokerError(
                "CONNECTION_OR_FORMAT",
                "Broker connection failed or returned invalid JSON. Check your endpoint and session.",
            ) from None
        # Official docs show both single-object and single-element array envelopes.
        if isinstance(body, list) and len(body) == 1:
            body = body[0]
        if not isinstance(body, dict) or body.get("type") != "success" or "result" not in body:
            raise BrokerError(
                "BROKER_RESPONSE", "Broker rejected the request or returned an unsupported response envelope."
            )
        return body["result"]
