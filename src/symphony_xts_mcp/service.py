"""Bounded read orchestration and redaction shared by MCP and the local chart."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from pydantic import ValidationError

from .client import BrokerError, Client
from .config import ConfigError, load
from .models import Bar, Instrument, TrendRequest
from .trend import IST, analyze

PRIVATE_KEYS = {
    "token",
    "accesstoken",
    "sessiontoken",
    "usersession",
    "authorization",
    "secretkey",
    "apikey",
    "appkey",
    "password",
    "pan",
    "panid",
    "pannumber",
    "email",
    "emailid",
    "mobileno",
    "mobile",
    "mobilenumber",
    "phone",
    "phonenumber",
    "accountnumber",
    "bankaccountnumber",
    "bankifsccode",
    "bankdetails",
    "residentialaddress",
    "residaddress",
    "officeaddress",
    "clientid",
    "customerid",
    "userid",
    "loginid",
    "accountid",
    "uniquekey",
}


def sanitize(value, secrets=()):
    if isinstance(value, dict):
        return {
            str(k): "[redacted]" if re.sub("[^a-z0-9]", "", str(k).lower()) in PRIVATE_KEYS else sanitize(v, secrets)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [sanitize(v, secrets) for v in value]
    if isinstance(value, str):
        for secret in sorted(secrets, key=len, reverse=True):
            if secret:
                value = value.replace(secret, "[redacted]")
        return value
    return value


def parse_ohlc(result):
    if not isinstance(result, dict):
        raise BrokerError("OHLC_FORMAT", "Unsupported candle response. Broker-specific format needs an adapter.")
    raw = result.get("dataReponse", result.get("dataResponse"))
    if not isinstance(raw, str):
        raise BrokerError("OHLC_FORMAT", "Missing XTS candle dataReponse field.")
    if not raw.strip():
        return []
    bars = []
    for row in re.split("[,\n]+", raw.strip()):
        fields = row.strip().rstrip("|").split("|")
        if len(fields) not in (6, 7, 8):
            raise BrokerError("OHLC_FORMAT", "Unsupported XTS candle record width.")
        try:
            bars.append(
                Bar(
                    time=int(fields[0]),
                    open=float(fields[1]),
                    high=float(fields[2]),
                    low=float(fields[3]),
                    close=float(fields[4]),
                    volume=float(fields[5]),
                ).model_dump()
            )
        except (ValueError, ValidationError):
            raise BrokerError("OHLC_FORMAT", "Invalid OHLC, volume or UTC-second candle timestamp.") from None
    if len(bars) > 10000 or any(a["time"] >= b["time"] for a, b in zip(bars, bars[1:])):
        raise BrokerError("OHLC_FORMAT", "Candle history exceeds 10,000 bars or is not uniquely ordered.")
    return bars


class Service:
    def __init__(self, loader=load, transport=None):
        self.loader, self.transport = loader, transport

    def _call(self, fn):
        try:
            config = self.loader()
            data = fn(Client(config, self.transport))
            return {
                "ok": True,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "data": sanitize(data, config.secrets),
            }
        except ConfigError as exc:
            return {"ok": False, "error": "CONFIGURATION", "message": str(exc)}
        except BrokerError as exc:
            return {"ok": False, "error": exc.code, "message": str(exc)}
        except (ValueError, TypeError, KeyError):
            return {
                "ok": False,
                "error": "INVALID_INPUT_OR_SCHEMA",
                "message": "Invalid input or unsupported broker response. Check the documented schema.",
            }

    def status(self):
        return self._call(
            lambda c: dict(
                read_only=True,
                marketdata_configured=bool(c.config.marketdata_url and c.config.marketdata_token),
                interactive_configured=bool(c.config.interactive_url and c.config.interactive_token),
                streaming=False,
                chart_transport="REST snapshot refresh",
                login_performed=False,
            )
        )

    def account(self, operation, day_or_net="NetWise"):
        def read(c):
            params = {"clientID": c.config.client_id} if c.config.client_id else {}
            if operation == "positions":
                if day_or_net not in ("DayWise", "NetWise"):
                    raise ValueError
                params["dayOrNet"] = day_or_net
            if operation == "holdings":
                params["type"] = "all"
            if operation not in ("profile", "balance", "holdings", "positions", "orders", "trades"):
                raise ValueError
            return c.read(operation, params=params)

        return self._call(read)

    def search(self, query, limit=20):
        def read(c):
            if not isinstance(query, str) or not 1 <= len(query.strip()) <= 80 or not 1 <= limit <= 50:
                raise ValueError
            result = c.read("search", params={"searchString": query.strip()})
            if not isinstance(result, list):
                raise BrokerError("SEARCH_FORMAT", "Instrument search did not return a list.")
            return dict(instruments=result[:limit], truncated=len(result) > limit)

        return self._call(read)

    def quotes(self, instruments, message_code=1501):
        def read(c):
            if not 1 <= len(instruments) <= 50 or message_code not in (1501, 1502):
                raise ValueError
            rows = [Instrument.model_validate(i).model_dump() for i in instruments]
            result = c.read("quotes", payload=dict(instruments=rows, xtsMessageCode=message_code, publishFormat="JSON"))
            if not isinstance(result, dict) or "listQuotes" not in result:
                raise BrokerError("QUOTE_FORMAT", "Missing XTS listQuotes field.")
            quotes = result["listQuotes"]
            quotes = quotes if isinstance(quotes, list) else [quotes]
            decoded = [json.loads(q) if isinstance(q, str) else q for q in quotes]
            if not all(isinstance(q, dict) for q in decoded) or len(decoded) > 50:
                raise BrokerError("QUOTE_FORMAT", "Unsupported quote records.")
            return dict(
                quotes=decoded,
                snapshot_only=True,
                timestamp_note="fetched_at is receipt time, not verified exchange freshness; provider timestamps remain raw.",
            )

        return self._call(read)

    def history(self, segment, instrument_id, start_seconds, end_seconds, interval="5m"):
        def read(c):
            Instrument(exchangeSegment=segment, exchangeInstrumentID=instrument_id)
            if (
                interval not in ("1m", "5m", "15m", "30m", "1h", "1d")
                or not isinstance(start_seconds, int)
                or not isinstance(end_seconds, int)
                or not 0 <= start_seconds < end_seconds <= 4102444800
                or end_seconds - start_seconds > 31 * 86400
            ):
                raise ValueError
            compression = {"1m": "60", "5m": "300", "15m": "900", "30m": "1800", "1h": "3600", "1d": "D"}[interval]

            # English month names, independent of the user's OS locale.
            def format_time(seconds):
                d = datetime.fromtimestamp(seconds, IST)
                month = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")[
                    d.month - 1
                ]
                return f"{month} {d.day:02d} {d.year:04d} {d:%H%M%S}"

            result = c.read(
                "ohlc",
                params=dict(
                    exchangeSegment=segment,
                    exchangeInstrumentID=instrument_id,
                    startTime=format_time(start_seconds),
                    endTime=format_time(end_seconds),
                    compressionValue=compression,
                ),
            )
            bars = parse_ohlc(result)
            if any(b["time"] < start_seconds or b["time"] > end_seconds for b in bars):
                raise BrokerError(
                    "TIMESTAMP_MISMATCH",
                    "Broker candles fall outside the requested UTC range; verify broker timestamp conventions.",
                )
            return dict(
                bars=bars,
                interval=interval,
                exchange_segment=segment,
                instrument_id=instrument_id,
                available=bool(bars),
                price_units="Broker JSON price units retained; verify your broker contract before use.",
                warnings=["History availability and corporate-action adjustments depend on the broker."],
            )

        return self._call(read)

    def analyze(self, payload):
        try:
            return {"ok": True, "data": analyze(TrendRequest.model_validate(payload))}
        except (ValueError, TypeError):
            return {
                "ok": False,
                "error": "INVALID_CANDLES",
                "message": "Use valid, ordered OHLCV candles and documented indicator settings.",
            }
