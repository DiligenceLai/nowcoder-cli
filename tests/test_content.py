from __future__ import annotations

from nowcoder_cli.client.content import parse_entity_ref, project_posts
from nowcoder_cli.errors import UnsupportedEntityError


def test_parse_numeric_content_id():
    ref = parse_entity_ref("123456789")
    assert ref.kind == "content"
    assert ref.value == "123456789"
    assert ref.url == "https://www.nowcoder.com/discuss/123456789"


def test_parse_uuid_moment_id():
    value = "a" * 32
    ref = parse_entity_ref(value)
    assert ref.kind == "moment"
    assert ref.value == value
    assert ref.url.endswith(value)


def test_parse_urls():
    assert parse_entity_ref("https://www.nowcoder.com/discuss/123").kind == "content"
    assert parse_entity_ref("https://www.nowcoder.com/feed/main/detail/" + "b" * 32).kind == "moment"


def test_parse_bad_input():
    import pytest

    with pytest.raises(UnsupportedEntityError):
        parse_entity_ref("not-an-id")


def test_project_posts_both_entities():
    import json
    from pathlib import Path

    payload = json.loads((Path(__file__).parent / "fixtures" / "search.json").read_text(encoding="utf-8"))
    posts = project_posts(payload["data"]["records"], source="search")
    assert len(posts) == 2
    moment = next(p for p in posts if p.post_type == "moment")
    content = next(p for p in posts if p.post_type == "content")
    assert moment.title == "字节多模态大模型算法岗实习一面"
    assert "[图片:" in moment.content
    assert content.title == "讨论帖标题"
    assert "bad()" not in content.content
    assert content.likes == 10


def test_html_sanitization_strips_control_chars():
    from nowcoder_cli.utils.parser import html_to_markdown

    out = html_to_markdown("hello\x1b[31mred\x1b[0m<script>x()</script>")
    assert "x()" not in out
    assert "\x1b" not in out
    assert "red" in out


def test_project_comments_shapes():
    from nowcoder_cli.client.content import project_comments

    payload = {
        "success": True,
        "code": 0,
        "data": {
            "current": 1,
            "total": 2,
            "totalPage": 1,
            "records": [
                {
                    "id": "1001",
                    "authorId": "42",
                    "userBrief": {"userId": 42, "nickname": "alice", "educationInfo": "X大学"},
                    "content": "<p>第一条评论</p>",
                    "pureText": "第一条评论",
                    "createTime": "1796975752000",
                    "ip4Location": "浙江",
                    "toCommentId": "0",
                    "frequencyData": {"likeCnt": 3, "commentCnt": 0},
                },
                {
                    "id": "1002",
                    "authorId": "43",
                    "userBrief": {"userId": 43, "nickname": "bob"},
                    "content": "回复内容",
                    "pureText": "回复内容",
                    "createTime": "1796975753000",
                    "toCommentId": "1001",
                    "toUserBrief": {"nickname": "alice"},
                    "frequencyData": {"likeCnt": 0, "commentCnt": 0},
                },
            ],
        },
    }
    page = project_comments(payload)
    assert page.total == 2
    assert page.total_pages == 1
    assert len(page.comments) == 2
    first, second = page.comments
    assert first.author.name == "alice"
    assert first.content == "第一条评论"
    assert first.likes == 3
    assert first.location == "浙江"
    assert first.is_reply is False
    assert second.is_reply is True
    assert second.to_author == "alice"


def test_search_tag_and_order_cache_keys():
    """search 的 tag/order 必须进入缓存键，避免互相污染。"""
    from nowcoder_cli.client.api import NowcoderAPI

    api = NowcoderAPI.__new__(NowcoderAPI)  # 不走 __init__，只测 key 生成
    api.t_cookie = "x"
    k1 = api._cache_key("search", "q", 10, 1, None, "relevance")
    k2 = api._cache_key("search", "q", 10, 1, "面经", "relevance")
    k3 = api._cache_key("search", "q", 10, 1, "面经", "latest")
    assert k1 != k2
    assert k2 != k3
