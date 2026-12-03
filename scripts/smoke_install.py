"""Install the built wheel in a clean environment, outside the checkout."""

import os
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

SMOKE = r"""
import asyncio,json,os,subprocess,sys
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
from symphony_xts_mcp import __version__
from symphony_xts_mcp.chart import ASSETS
assert __version__=='0.1.0'
assert (ASSETS/'vendor/openalgo-charts.widget.standalone.js').is_file()
async def run():
    for target,key in [('claude','mcpServers'),('vscode','servers')]:
        config=json.loads(subprocess.check_output([sys.executable,'-m','symphony_xts_mcp','--config',os.path.join(os.getcwd(),'absent.json'),'client-config',target],text=True))
        launch=config[key]['symphony-xts']
        async with stdio_client(StdioServerParameters(command=launch['command'],args=launch['args'],env=dict(os.environ))) as (read,write):
            async with ClientSession(read,write) as session:
                await session.initialize()
                assert len((await session.list_tools()).tools)==12
                assert len((await session.list_prompts()).prompts)==3
                reply=await session.call_tool('xts_status',{})
                assert json.loads(reply.content[0].text)['data']['marketdata_configured'] is False
asyncio.run(run())
print('Fresh-wheel smoke passed: generated client commands, stdio MCP, 12 tools, 3 prompts, packaged chart assets.')
"""
root = Path(sys.argv[1]).resolve(strict=True)
env = {k: v for k, v in os.environ.items() if not k.startswith("XTS_") and k not in ("PYTHONPATH", "PYTHONHOME")}
with tempfile.TemporaryDirectory(prefix="xts-install-smoke-") as directory:
    folder = Path(directory)
    venv.create(folder / "venv", with_pip=True)
    python = folder / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.run([str(python), "-m", "pip", "install", str(root), "--quiet"], check=True, env=env)
    subprocess.run([str(python), "-c", SMOKE], cwd=folder, env=env, check=True, timeout=90)
