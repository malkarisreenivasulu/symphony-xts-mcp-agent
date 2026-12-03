import json
import os

import pytest

from symphony_xts_mcp.config import Config, ConfigError, load, save


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for name in (
        "XTS_MARKETDATA_URL",
        "XTS_MARKETDATA_TOKEN",
        "XTS_INTERACTIVE_URL",
        "XTS_INTERACTIVE_TOKEN",
        "XTS_CLIENT_ID",
        "XTS_MCP_CONFIG",
    ):
        monkeypatch.delenv(name, raising=False)


def test_missing_and_roundtrip_are_private(tmp_path, config):
    path = tmp_path / "private" / "credentials.json"
    assert load(path) == Config()
    save(config, path)
    assert load(path) == config
    if os.name == "posix":
        assert path.stat().st_mode & 0o777 == 0o600
    assert config.marketdata_token not in repr(config)


def test_environment_overrides_one_service(tmp_path, config, monkeypatch):
    path = save(config, tmp_path / "credentials.json")
    monkeypatch.setenv("XTS_MARKETDATA_TOKEN", "replacement-test-token")
    assert load(path).marketdata_token == "replacement-test-token"
    assert load(path).interactive_token == config.interactive_token


@pytest.mark.parametrize(
    "url",
    [
        "http://broker.example/api",
        "https://user:secret@broker.example/api",
        "https://broker.example/api?token=secret",
        "file:///tmp/x",
        "https://broker.example/api#fragment",
    ],
)
def test_invalid_endpoints_are_rejected_without_echo(url):
    with pytest.raises(ConfigError) as error:
        Config(marketdata_url=url)
    assert url not in str(error.value)


def test_bad_config_and_permissions(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{bad")
    path.chmod(0o600)
    with pytest.raises(ConfigError):
        load(path)
    path.write_text(json.dumps({"unexpected": "private-value"}))
    with pytest.raises(ConfigError):
        load(path)
    if os.name == "posix":
        path.write_text("{}")
        path.chmod(0o644)
        with pytest.raises(ConfigError):
            load(path)


def test_no_header_injection():
    with pytest.raises(ConfigError):
        Config(marketdata_token="test\r\nX-Injected: yes")
