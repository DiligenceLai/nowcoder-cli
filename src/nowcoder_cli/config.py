"""Application configuration and platform paths."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "nowcoder-cli"
KEYRING_SERVICE = "nowcoder-cli"
KEYRING_ACCOUNT = "t-cookie"
KEYRING_UID_ACCOUNT = "uid"


def _config_home() -> Path:
    override = os.getenv("NOWCODER_CLI_CONFIG_DIR")
    if override:
        return Path(override).expanduser()
    return Path(os.getenv("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / APP_NAME


def _cache_home() -> Path:
    override = os.getenv("NOWCODER_CLI_CACHE_DIR")
    if override:
        return Path(override).expanduser()
    return Path(os.getenv("XDG_CACHE_HOME", str(Path.home() / ".cache"))) / APP_NAME


@dataclass(frozen=True)
class Config:
    config_dir: Path
    cache_dir: Path
    cache_ttl_seconds: int = 300
    timeout_seconds: float = 30.0
    impersonate_profile: str = "chrome124"

    @classmethod
    def from_env(cls) -> Config:
        def as_int(name: str, default: int) -> int:
            try:
                return int(os.getenv(name, str(default)))
            except ValueError:
                return default

        def as_float(name: str, default: float) -> float:
            try:
                return float(os.getenv(name, str(default)))
            except ValueError:
                return default

        return cls(
            config_dir=_config_home(),
            cache_dir=_cache_home(),
            cache_ttl_seconds=as_int("NOWCODER_CLI_CACHE_TTL", 300),
            timeout_seconds=as_float("NOWCODER_CLI_TIMEOUT", 30.0),
            impersonate_profile=os.getenv("NOWCODER_CLI_IMPERSONATE", "chrome124"),
        )
