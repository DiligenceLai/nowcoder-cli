"""Small file-based TTL cache.

Only safe, read-only, normalized responses are cached. Callers are responsible
for choosing cache keys that include the auth identity and schema version.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any


class TTLCache:
    def __init__(self, root: Path, ttl_seconds: int):
        self.root = root
        self.ttl_seconds = max(0, ttl_seconds)
        self.root.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.root, 0o700)
        except OSError:
            pass

    def _path(self, key: str) -> Path:
        # Safe filename from a hashed key; caller supplies a descriptive key.
        import hashlib

        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return self.root / f"{digest}.json"

    def get(self, key: str) -> Any | None:
        if self.ttl_seconds <= 0:
            return None
        path = self._path(key)
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        expires_at = payload.get("expires_at", 0)
        if time.time() > expires_at:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
            return None
        return payload.get("value")

    def set(self, key: str, value: Any) -> None:
        if self.ttl_seconds <= 0:
            return
        path = self._path(key)
        payload = {
            "expires_at": time.time() + self.ttl_seconds,
            "value": value,
        }
        path.write_text(
            json.dumps(payload, ensure_ascii=False, default=str), encoding="utf-8"
        )
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass

    def clear(self) -> None:
        for path in self.root.glob("*.json"):
            try:
                path.unlink()
            except OSError:
                pass
