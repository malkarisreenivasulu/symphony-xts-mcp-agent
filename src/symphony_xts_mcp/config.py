"""Per-user configuration, outside the checkout; never an MCP argument."""

from __future__ import annotations

import json
import os
import stat
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlsplit


class ConfigError(ValueError):
    """Credential-free message suitable for the terminal."""


def default_path() -> Path:
    base = Path(os.environ["APPDATA"]) if os.name == "nt" and os.environ.get("APPDATA") else Path.home() / ".config"
    return base / "symphony-xts-mcp" / "credentials.json"


@dataclass(frozen=True, repr=False)
class Config:
    marketdata_url: str = ""
    marketdata_token: str = ""
    interactive_url: str = ""
    interactive_token: str = ""
    client_id: str = ""

    def __post_init__(self):
        for name, value in asdict(self).items():
            if not isinstance(value, str) or any(ord(c) < 32 or ord(c) == 127 for c in value):
                raise ConfigError("Settings must be single-line text values.")
            if len(value) > 16384:
                raise ConfigError("Configuration value exceeds its size limit.")
            if name.endswith("_url") and value:
                try:
                    parsed = urlsplit(value)
                    valid = (
                        parsed.scheme == "https"
                        and parsed.hostname
                        and not (parsed.username or parsed.password or parsed.query or parsed.fragment)
                    )
                    if not valid:
                        raise ValueError
                    _ = parsed.port
                except ValueError:
                    raise ConfigError(
                        "Broker base URLs must be HTTPS without credentials, queries or fragments."
                    ) from None

    @property
    def secrets(self) -> tuple[str, ...]:
        return tuple(v for v in (self.marketdata_token, self.interactive_token, self.client_id) if v)


def load(path: Path | None = None) -> Config:
    path = path or Path(os.environ.get("XTS_MCP_CONFIG", default_path()))
    data = {}
    if path.exists():
        try:
            if os.name == "posix" and stat.S_IMODE(path.stat().st_mode) & 0o077:
                raise ConfigError("Credentials file must be private: chmod 600 the file.")
            if path.stat().st_size > 65536:
                raise ValueError
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or set(data) - set(Config.__dataclass_fields__):
                raise ValueError
        except (OSError, UnicodeError, ValueError) as exc:
            if isinstance(exc, ConfigError):
                raise
            raise ConfigError("Invalid credentials file; run configure again.") from None
    for name in Config.__dataclass_fields__:
        env = "XTS_" + name.upper()
        if env in os.environ:
            data[name] = os.environ[env]
    return Config(**data)


def save(config: Config, path: Path | None = None) -> Path:
    path = path or default_path()
    if path.is_symlink():
        raise ConfigError("Refusing to replace a symbolic-link credentials file.")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".credentials-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            os.chmod(temporary, 0o600)
            json.dump(asdict(config), handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return path
