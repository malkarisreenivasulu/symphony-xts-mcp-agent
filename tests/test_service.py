import httpx
import pytest

from symphony_xts_mcp.client import ROUTES, BrokerError, Client
from symphony_xts_mcp.config import Config
from symphony_xts_mcp.service import Service, parse_ohlc, sanitize


def test_account_routes_are_reads_and_tokens_are_separate(mock_service, config):
    service, requests = mock_service
    for operation in ("profile", "balance", "holdings", "positions", "orders", "trades"):
        result = service.account(operation)
        assert result["ok"]
        assert config.interactive_token not in str(result)
        assert "private@example.invalid" not in str(result)
        assert "TEST-CLIENT" not in str(result)
        assert requests[-1].method == "GET"
        assert requests[-1].headers["Authorization"] == config.interactive_token
    assert requests[3].url.params["dayOrNet"] == "NetWise"
    assert service.quotes([dict(exchangeSegment=1, exchangeInstrumentID=2885)])["ok"]
    assert requests[-1].headers["Authorization"] == config.marketdata_token
    assert service.search("EXAMPLE")["ok"]
    assert set(ROUTES) == {
        "profile",
        "balance",
        "holdings",
        "positions",
        "orders",
        "trades",
        "search",
        "instruments",
        "quotes",
        "ohlc",
        "indexes",
    }
    assert all(method == "GET" or op in ("quotes", "instruments") for op, (_, method, _) in ROUTES.items())


def test_history_parse_params_and_no_hidden_mutations(mock_service):
    service, requests = mock_service
    result = service.history(1, 2885, 1700000000, 1700030000, "5m")
    assert result["ok"] and len(result["data"]["bars"]) == 100
    request = requests[-1]
    assert request.url.params["compressionValue"] == "300"
    assert request.url.params["startTime"] == "Nov 15 2023 034320"
    assert request.method == "GET"
    assert not service.history(1, 2885, 1700000000, 1800000000, "5m")["ok"]
    assert len(requests) == 1


@pytest.mark.parametrize(
    "status,body,code",
    [
        (401, {}, "SESSION_OR_PERMISSION"),
        (403, {}, "SESSION_OR_PERMISSION"),
        (429, {}, "RATE_LIMITED"),
        (500, {}, "HTTP_ERROR"),
        (200, {"type": "error", "description": "secret raw error"}, "BROKER_RESPONSE"),
        (200, {}, "BROKER_RESPONSE"),
    ],
)
def test_http_and_business_failures_are_redacted(config, status, body, code):
    service = Service(lambda: config, httpx.MockTransport(lambda request: httpx.Response(status, json=body)))
    result = service.account("profile")
    assert result["error"] == code
    assert "secret raw error" not in str(result)
    assert config.interactive_token not in str(result)


def test_html_redirect_and_invalid_search_are_not_success(config):
    for response in (
        httpx.Response(200, text="<html>secret</html>"),
        httpx.Response(302, headers={"Location": "https://other.example/"}),
        httpx.Response(200, json={"type": "success", "result": {}}),
    ):
        service = Service(lambda: config, httpx.MockTransport(lambda request: response))
        assert not service.search("NIFTY")["ok"]


def test_missing_configuration_does_not_use_network():
    def fail(request):
        raise AssertionError("No HTTP expected")

    service = Service(lambda: Config(), httpx.MockTransport(fail))
    assert service.status()["data"]["marketdata_configured"] is False
    assert service.account("profile")["error"] == "NOT_CONFIGURED"


@pytest.mark.parametrize(
    "raw",
    [
        "garbage",
        "1700000000000|100|101|99|100|100|0|",
        "1700000000|100|99|98|100|100|0|",
        "1700000000|100|101|99|100|-1|0|",
    ],
)
def test_invalid_ohlc_fails_explicitly(raw):
    with pytest.raises(BrokerError):
        parse_ohlc({"dataReponse": raw})


def test_no_arbitrary_http_route(config):
    with pytest.raises(BrokerError):
        Client(config).read("place_order")


def test_redacts_nested_and_echoed_credentials(config):
    result = sanitize(
        {
            "secret_key": "unknown-secret",
            "PAN": "private-pan",
            "nested": [{"token": "unknown-session"}],
            "text": f"echo {config.marketdata_token}",
        },
        config.secrets,
    )
    assert "unknown-secret" not in str(result)
    assert "private-pan" not in str(result)
    assert config.marketdata_token not in str(result)


def test_invalid_instruments_rejected_before_network(mock_service):
    service, requests = mock_service
    assert not service.quotes([{"exchangeSegment": 999, "exchangeInstrumentID": 1}])["ok"]
    assert not service.quotes([{"exchangeSegment": 1, "exchangeInstrumentID": 1, "orderSide": "BUY"}])["ok"]
    assert requests == []


def test_documented_array_envelope(config):
    client = Client(
        config, httpx.MockTransport(lambda request: httpx.Response(200, json=[{"type": "success", "result": []}]))
    )
    assert client.read("search") == []
