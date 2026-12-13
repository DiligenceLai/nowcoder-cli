"""Entity reference parsing and payload projection.

Handles Nowcoder's two post families:
  - content: numeric id, /discuss/<id>, entityType 8
  - moment: 32-char uuid, /feed/main/detail/<uuid>, entityType 74
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from ..errors import (
    ArgumentError,
    NotFoundError,
    ParseError,
    UnsupportedEntityError,
)
from ..models import Author, Comment, CommentPage, EntityRef, Post, PostDetail
from ..utils.parser import html_to_markdown

UUID_PATTERN = re.compile(r"^[0-9a-f]{32}$", re.IGNORECASE)
NUMERIC_PATTERN = re.compile(r"^[1-9]\d*$")
CONTENT_FEED_TYPE = 250
CONTENT_ENTITY_TYPE = 8
MOMENT_TYPE = 74


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return default


def _iso(value: Any) -> str:
    ms = _int(value)
    if ms <= 0:
        return ""
    try:
        return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat()
    except (ValueError, OSError, OverflowError):
        return ""


def _author(user: dict[str, Any], author_id: Any) -> Author:
    uid = str(_int(author_id, -1)) if _int(author_id, -1) > 0 else ""
    name = _text(user.get("nickname"))
    school = _text(user.get("educationInfo"))
    return Author(
        id=uid,
        name=name,
        url=f"https://www.nowcoder.com/users/{uid}" if uid else "",
        school=school,
    )


def parse_entity_ref(raw: str) -> EntityRef:
    """Parse a numeric id, a 32-char uuid, or a canonical Nowcoder URL."""
    from urllib.parse import urlparse

    value = (raw or "").strip()
    if not value:
        raise ArgumentError("An id or URL is required")
    if NUMERIC_PATTERN.fullmatch(value):
        return EntityRef(
            kind="content",
            value=value,
            url=f"https://www.nowcoder.com/discuss/{value}",
        )
    if UUID_PATTERN.fullmatch(value):
        value = value.lower()
        return EntityRef(
            kind="moment",
            value=value,
            url=f"https://www.nowcoder.com/feed/main/detail/{value}",
        )

    parsed = urlparse(value)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host not in ("nowcoder.com", "www.nowcoder.com"):
        raise UnsupportedEntityError(
            "Expected a numeric id, a 32-char uuid, or a canonical https://www.nowcoder.com URL"
        )
    match = re.fullmatch(r"/discuss/([1-9]\d*)/?", parsed.path)
    if match:
        cid = match.group(1)
        return EntityRef("content", cid, f"https://www.nowcoder.com/discuss/{cid}")
    match = re.fullmatch(r"/feed/main/detail/([0-9a-f]{32})/?", parsed.path, re.IGNORECASE)
    if match:
        uuid = match.group(1).lower()
        return EntityRef("moment", uuid, f"https://www.nowcoder.com/feed/main/detail/{uuid}")
    raise UnsupportedEntityError(
        "Unsupported Nowcoder URL; expected /discuss/<id> or /feed/main/detail/<uuid>"
    )


def projection_from_record(raw: dict[str, Any], rank: int, source: str = "") -> Post | None:
    """Project a feed/search/record row into a normalized Post."""
    if not isinstance(raw, dict):
        return None
    data = raw.get("data") if isinstance(raw.get("data"), dict) else raw
    content_type = _int(raw.get("contentType")) or _int(data.get("contentType"))
    frequency = data.get("frequencyData") or {}
    user = data.get("userBrief") or {}
    if not isinstance(frequency, dict):
        frequency = {}
    if not isinstance(user, dict):
        user = {}

    moment = data.get("momentData") or {}
    content = data.get("contentData") or {}

    if content_type == MOMENT_TYPE and moment:
        uuid = _text(moment.get("uuid"))
        entity_id = str(_int(moment.get("id"), -1)) if _int(moment.get("id"), -1) > 0 else ""
        if not uuid:
            return None
        return Post(
            rank=rank,
            post_type="moment",
            id=uuid.lower(),
            uuid=uuid.lower(),
            entity_id=entity_id,
            url=f"https://www.nowcoder.com/feed/main/detail/{uuid.lower()}",
            title=_text(moment.get("title")) or "(untitled)",
            author=_author(user, moment.get("userId")),
            content=html_to_markdown(moment.get("content") or ""),
            likes=_int(frequency.get("likeCnt")),
            comments=_int(frequency.get("commentCnt")),
            views=_int(frequency.get("viewCnt")),
            time=_iso(moment.get("createdAt") or moment.get("editTime")),
            source=source,
        )

    if content_type in (CONTENT_FEED_TYPE, CONTENT_ENTITY_TYPE) and content:
        cid = str(_int(content.get("id"), -1)) if _int(content.get("id"), -1) > 0 else ""
        if not cid:
            return None
        uuid = _text(content.get("uuid"))
        return Post(
            rank=rank,
            post_type="content",
            id=cid,
            uuid=uuid.lower(),
            entity_id=str(_int(content.get("entityId"), -1)) if _int(content.get("entityId"), -1) > 0 else "",
            url=f"https://www.nowcoder.com/discuss/{cid}",
            title=_text(content.get("title")) or "(untitled)",
            author=_author(user, content.get("authorId")),
            content=html_to_markdown(content.get("content") or content.get("richText") or ""),
            likes=_int(frequency.get("likeCnt")),
            comments=_int(frequency.get("commentCnt")),
            views=_int(frequency.get("viewCnt")),
            time=_iso(content.get("createTime") or content.get("editTime")),
            source=source,
        )
    return None


def project_posts(records: Any, source: str = "", limit: int | None = None) -> list[Post]:
    if not isinstance(records, list):
        raise ParseError(f"Nowcoder {source} returned malformed records")
    posts: list[Post] = []
    for raw in records:
        post = projection_from_record(raw, len(posts) + 1, source)
        if post:
            posts.append(post)
        if limit and len(posts) >= limit:
            break
    return posts


def project_detail(data: dict[str, Any], ref: EntityRef) -> PostDetail:
    """Project a detail payload into a normalized PostDetail."""
    if not isinstance(data, dict) or not isinstance(data.get("frequencyData"), dict):
        raise ParseError("Nowcoder detail returned malformed data")
    frequency = data.get("frequencyData")
    user = data.get("userBrief") or {}
    uuid = _text(data.get("uuid")).lower()
    entity_id = str(_int(data.get("entityId"), -1)) if _int(data.get("entityId"), -1) > 0 else ""

    if ref.kind == "content":
        cid = str(_int(data.get("id"), -1)) if _int(data.get("id"), -1) > 0 else ""
        if not cid:
            raise NotFoundError("Content post not found")
        body = data.get("richText") or data.get("content") or ""
        author = _author(user, data.get("authorId"))
        title = _text(data.get("title")) or "(untitled)"
        timestamp = data.get("createTime")
        post_id = cid
    else:
        if not uuid:
            uuid = ref.value
        body = data.get("content") or ""
        author = _author(user, data.get("userId"))
        title = _text(data.get("title")) or _text(data.get("newTitle")) or "(untitled)"
        timestamp = data.get("createdAt")
        post_id = uuid

    return PostDetail(
        rank=1,
        post_type=ref.kind,
        id=post_id,
        uuid=uuid,
        entity_id=entity_id,
        url=ref.url,
        title=title,
        author=author,
        content=html_to_markdown(body),
        likes=_int(frequency.get("likeCnt")),
        comments=_int(frequency.get("commentCnt")),
        views=_int(frequency.get("viewCnt")),
        time=_iso(timestamp),
        source="detail",
        location=_text(data.get("ip4Location")),
    )


def project_comments(payload: dict[str, Any], page: int = 1) -> CommentPage:
    """Project the comment/list-by-page payload into a CommentPage."""
    data = payload.get("data")
    if not isinstance(data, dict):
        raise ParseError("Nowcoder comments returned malformed data")
    records = data.get("records") or []
    if not isinstance(records, list):
        raise ParseError("Nowcoder comments returned malformed records")

    comments: list[Comment] = []
    for raw in records:
        if not isinstance(raw, dict):
            continue
        user = raw.get("userBrief") or {}
        frequency = raw.get("frequencyData") or {}
        if not isinstance(user, dict):
            user = {}
        if not isinstance(frequency, dict):
            frequency = {}
        to_user = raw.get("toUserBrief") or {}
        to_name = _text(to_user.get("nickname")) if isinstance(to_user, dict) else ""
        # Prefer pureText (already de-HTML'd); fall back to content.
        body = raw.get("pureText") or raw.get("content") or ""
        text = html_to_markdown(body) if isinstance(body, str) else ""
        if not text and isinstance(body, str):
            text = body.strip()

        comments.append(
            Comment(
                id=str(raw.get("id") or ""),
                author=_author(user, raw.get("authorId")),
                content=text,
                likes=_int(frequency.get("likeCnt")),
                replies=_int(frequency.get("commentCnt")),
                time=_iso(raw.get("createTime")),
                location=_text(raw.get("ip4Location")),
                to_author=to_name,
                is_reply=str(raw.get("toCommentId") or "0") != "0" or bool(to_name),
            )
        )

    return CommentPage(
        total=_int(data.get("total")),
        page=_int(data.get("current"), page) or page,
        total_pages=_int(data.get("totalPage")),
        comments=comments,
    )
