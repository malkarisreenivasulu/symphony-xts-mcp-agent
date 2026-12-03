import httpx
import pytest

from symphony_xts_mcp.config import Config
from symphony_xts_mcp.service import Service


@pytest.fixture
def config():
    return Config(
        marketdata_url="https://broker.example/apibinarymarketdata",
        marketdata_token="test-market-session-not-real",
        interactive_url="https://broker.example/interactive",
        interactive_token="test-account-session-not-real",
        client_id="TEST-CLIENT",
    )


@pytest.fixture
def mock_service(config):
    requests = []

    def handler(request):
        requests.append(request)
        path = request.url.path
        if path.endswith("/search/instruments"):
            result = [dict(ExchangeSegment=1, ExchangeInstrumentID=2885, Description="EXAMPLE")]
        elif path.endswith("/instruments/quotes"):
            result = {
                "listQuotes": ['{"ExchangeSegment":1,"ExchangeInstrumentID":2885,"Touchline":{"LastTradedPrice":100}}']
            }
        elif path.endswith("/instruments/ohlc"):
            result = {
                "dataReponse": ",".join(
                    f"{1700000000 + i * 300}|{100 + i}|{101 + i}|{99 + i}|{100 + i}|100|0|" for i in range(100)
                )
            }
        else:
            result = {
                "ClientID": "TEST-CLIENT",
                "EmailId": "private@example.invalid",
                "nested": {"access_token": config.interactive_token},
                "value": 100,
            }
        return httpx.Response(200, json={"type": "success", "result": result})

    return Service(loader=lambda: config, transport=httpx.MockTransport(handler)), requests
