from __future__ import annotations

from nowcoder_cli.client.content import parse_entity_ref, project_detail
from nowcoder_cli.models import EntityRef


def test_project_moment_detail():
    ref = parse_entity_ref("c" * 32)
    data = {
        "uuid": "c" * 32,
        "id": 12345,
        "entityId": 12345,
        "userId": 999,
        "userBrief": {"userId": 999, "nickname": "test"},
        "title": "标题",
        "content": "<p>内容</p>",
        "createdAt": 1797135622000,
        "ip4Location": "北京",
        "frequencyData": {"likeCnt": 1, "commentCnt": 2, "viewCnt": 3},
    }
    detail = project_detail(data, ref)
    assert detail.post_type == "moment"
    assert detail.id == "c" * 32
    assert detail.location == "北京"
    assert detail.content == "内容"


def test_project_content_detail():
    ref = EntityRef("content", "987654", "https://www.nowcoder.com/discuss/987654")
    data = {
        "id": 987654,
        "uuid": "d" * 32,
        "entityId": 555,
        "authorId": 42,
        "userBrief": {"userId": 42, "nickname": "author"},
        "title": "讨论",
        "richText": "<div>正文</div>",
        "createTime": 1797135622000,
        "frequencyData": {"likeCnt": 4, "commentCnt": 5, "viewCnt": 6},
    }
    detail = project_detail(data, ref)
    assert detail.post_type == "content"
    assert detail.id == "987654"
    assert detail.content == "正文"
