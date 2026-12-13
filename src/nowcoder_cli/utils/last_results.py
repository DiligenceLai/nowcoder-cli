"""Persist the most recent list/search result so users can refer to items
by their 1-based rank (e.g. ``nowcoder post view 3``).

Only id/type/title are stored (no content, no credentials), with restrictive
file permissions.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from ..models import Post


def _path(config_dir: Path) -> Path:
    return config_dir / "last_results.json"


def save(config_dir: Path, posts: list[Post], *, source: str) -> None:
    """Record the latest result set (overwrites)."""
    if not posts:
        return
    config_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "source": source,
        "items": [
            {"rank": p.rank, "id": p.id, "post_type": p.post_type, "title": p.title}
            for p in posts
        ],
    }
    path = _path(config_dir)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def load(config_dir: Path) -> dict[str, Any] | None:
    path = _path(config_dir)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def resolve(config_dir: Path, rank: int) -> str | None:
    """Return the id stored at the given 1-based rank, if any."""
    data = load(config_dir)
    if not data:
        return None
    for item in data.get("items") or []:
        if int(item.get("rank", -1)) == rank:
            return item.get("id")
    return None
