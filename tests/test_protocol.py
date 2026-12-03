import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.memory import create_connected_server_and_client_session

from symphony_xts_mcp.server import create_server


def test_all_tools_and_prompts_over_mcp(mock_service):
    service, requests = mock_service

    async def run():
        async with create_connected_server_and_client_session(create_server(service)) as session:
            tools = (await session.list_tools()).tools
            assert len(tools) == 12
            assert all(t.annotations.readOnlyHint and not t.annotations.destructiveHint for t in tools)
            arguments = {
                "xts_status": {},
                "xts_profile": {},
                "xts_balance": {},
                "xts_holdings": {},
                "xts_positions": {},
                "xts_order_book": {},
                "xts_trade_book": {},
                "xts_search_instruments": {"query": "EXAMPLE"},
                "xts_quotes": {"instruments": [{"exchangeSegment": 1, "exchangeInstrumentID": 2885}]},
                "xts_historical_candles": dict(
                    exchange_segment=1,
                    instrument_id=2885,
                    from_seconds=1700000000,
                    to_seconds=1700030000,
                    interval="5m",
                ),
                "xts_trend_review": dict(
                    exchange_segment=1,
                    instrument_id=2885,
                    from_seconds=1700000000,
                    to_seconds=1700030000,
                    interval="5m",
                ),
                "xts_analyze_candles": {
                    "request": {
                        "bars": [{"time": 1700000000, "open": 100, "high": 101, "low": 99, "close": 100, "volume": 100}]
                    }
                },
            }
            for tool in tools:
                response = await session.call_tool(tool.name, arguments[tool.name])
                assert not response.isError, (tool.name, response)
                data = json.loads(response.content[0].text)
                assert data["ok"], (tool.name, data)
                assert "test-account-session-not-real" not in str(response)
            bad = await session.call_tool("xts_quotes", {"instruments": []})
            assert bad.isError
            missing = await session.call_tool("xts_place_order", {})
            assert missing.isError
            prompts = (await session.list_prompts()).prompts
            assert len(prompts) == 3
            for prompt in prompts:
                assert (await session.get_prompt(prompt.name)).messages

    asyncio.run(run())
    assert requests


def test_generated_stdio_launch_configuration(tmp_path):
    import subprocess

    env = {k: v for k, v in os.environ.items() if not k.startswith("XTS_")}
    launch = json.loads(
        subprocess.check_output(
            [
                sys.executable,
                "-m",
                "symphony_xts_mcp",
                "--config",
                str(tmp_path / "absent.json"),
                "client-config",
                "claude",
            ],
            env=env,
            text=True,
        )
    )["mcpServers"]["symphony-xts"]

    async def run():
        async with stdio_client(StdioServerParameters(command=launch["command"], args=launch["args"], env=env)) as (
            read,
            write,
        ):
            async with ClientSession(read, write) as session:
                await session.initialize()
                assert len((await session.list_tools()).tools) == 12
                result = await session.call_tool("xts_status", {})
                assert json.loads(result.content[0].text)["data"]["marketdata_configured"] is False
                denied = await session.call_tool("xts_balance", {})
                assert json.loads(denied.content[0].text)["error"] == "NOT_CONFIGURED"

    asyncio.run(run())
