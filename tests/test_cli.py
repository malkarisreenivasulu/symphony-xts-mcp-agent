import json
import os
import subprocess
import sys


def invoke(tmp_path, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("XTS_")}
    return subprocess.run(
        [sys.executable, "-m", "symphony_xts_mcp", "--config", str(tmp_path / "absent.json"), *args],
        capture_output=True,
        text=True,
        env=env,
    )


def test_offline_doctor_and_unconfigured_online_are_distinct(tmp_path):
    offline = invoke(tmp_path, "doctor")
    assert offline.returncode == 0
    assert json.loads(offline.stdout)["data"]["marketdata_configured"] is False
    online = invoke(tmp_path, "doctor", "--online")
    assert online.returncode == 1
    assert json.loads(online.stdout)["online"]["configuration"]["error"] == "NOT_CONFIGURED"


def test_generated_vscode_json_contains_launch_only(tmp_path):
    result = invoke(tmp_path, "client-config", "vscode")
    assert result.returncode == 0
    launch = json.loads(result.stdout)["servers"]["symphony-xts"]
    assert set(launch) == {"type", "command", "args"}
    assert launch["type"] == "stdio"
    assert launch["args"][-1] == "serve"
