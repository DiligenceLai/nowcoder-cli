from __future__ import annotations

import json

from nowcoder_cli.models import Author, Post
from nowcoder_cli.utils import last_results


def _post(rank: int, pid: str) -> Post:
    return Post(
        rank=rank,
        post_type="content",
        id=pid,
        uuid="",
        entity_id="",
        url="",
        title=f"t{rank}",
        author=Author(),
        content="",
        likes=0,
        comments=0,
        views=0,
        time="",
    )


def test_save_and_resolve(tmp_path):
    posts = [_post(1, "111"), _post(2, "222")]
    last_results.save(tmp_path, posts, source="search:x")
    assert last_results.resolve(tmp_path, 1) == "111"
    assert last_results.resolve(tmp_path, 2) == "222"
    assert last_results.resolve(tmp_path, 9) is None


def test_save_skips_empty(tmp_path):
    last_results.save(tmp_path, [], source="search:x")
    assert last_results.load(tmp_path) is None


def test_resolve_without_file(tmp_path):
    assert last_results.resolve(tmp_path, 1) is None


def test_stored_payload_has_no_content(tmp_path):
    """只应保存 id/type/title，不应保存正文。"""
    posts = [_post(1, "111")]
    last_results.save(tmp_path, posts, source="search:x")
    raw = (tmp_path / "last_results.json").read_text(encoding="utf-8")
    data = json.loads(raw)
    item = data["items"][0]
    # 注意 "content" 也出现在 post_type 的取值里，这里只校验字段集合。
    assert set(item) == {"rank", "id", "post_type", "title"}
    assert "body" not in raw and "richText" not in raw
