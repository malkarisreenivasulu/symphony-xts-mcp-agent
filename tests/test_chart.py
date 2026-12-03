from starlette.testclient import TestClient

from symphony_xts_mcp.chart import create_app


def test_local_chart_assets_and_shared_studies(mock_service):
    service, requests = mock_service
    client = TestClient(create_app(service))
    assert client.get("/charts").status_code == 200
    assert requests == []
    for name in [
        "chart.js",
        "style.css",
        "vendor/openalgo-charts.standalone.js",
        "vendor/openalgo-charts.widget.standalone.js",
    ]:
        assert client.get("/assets/" + name).status_code == 200
    assert client.get("/assets/../../config.py").status_code == 404
    result = client.get(
        "/api/history", params=dict(segment=1, instrument=2885, interval="5m", **{"from": 1700000000, "to": 1700030000})
    ).json()
    assert result["ok"] and len(result["data"]["analysis"]["bars"]) == 100
    assert client.get("/api/quote?segment=1&instrument=2885").json()["ok"]
    assert client.get("/api/history?segment=1").status_code == 422
    assert not client.get("/api/quote?segment=999&instrument=1").json()["ok"]
