"""Stable domain models shared by all transports and presenters."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(slots=True)
class EntityRef:
    """A normalized reference to a Nowcoder post."""

    kind: str  # "content" or "moment"
    value: str  # numeric id for content, 32-char uuid for moment
    url: str
    entity_id: str | None = None
    uuid: str | None = None


@dataclass(slots=True)
class Author:
    id: str = ""
    name: str = ""
    url: str = ""
    school: str = ""


@dataclass(slots=True)
class Post:
    """Normalized list/search result."""

    rank: int
    post_type: str
    id: str
    uuid: str
    entity_id: str
    url: str
    title: str
    author: Author
    content: str
    likes: int
    comments: int
    views: int
    time: str
    source: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "rank": self.rank,
            "post_type": self.post_type,
            "id": self.id,
            "uuid": self.uuid,
            "entity_id": self.entity_id,
            "url": self.url,
            "title": self.title,
            "author": {
                "id": self.author.id,
                "name": self.author.name,
                "url": self.author.url,
                "school": self.author.school,
            },
            "content": self.content,
            "likes": self.likes,
            "comments": self.comments,
            "views": self.views,
            "time": self.time,
            "source": self.source,
        }


@dataclass(slots=True)
class PostDetail(Post):
    """Full post detail, adds location to the normalized post fields."""

    location: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data["location"] = self.location
        return data


@dataclass(slots=True)
class AuthStatus:
    authenticated: bool
    user_id: str | None = None
    nickname: str | None = None
    profile_url: str | None = None
    detail: str | None = None
    examined_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "authenticated": self.authenticated,
            "user_id": self.user_id,
            "nickname": self.nickname,
            "profile_url": self.profile_url,
            "detail": self.detail,
            "examined_at": self.examined_at,
        }


@dataclass(slots=True)
class Comment:
    """A single comment (top-level or nested reply)."""

    id: str
    author: Author
    content: str
    likes: int = 0
    replies: int = 0
    time: str = ""
    location: str = ""
    to_author: str = ""
    is_reply: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "author": {
                "id": self.author.id,
                "name": self.author.name,
                "url": self.author.url,
                "school": self.author.school,
            },
            "content": self.content,
            "likes": self.likes,
            "replies": self.replies,
            "time": self.time,
            "location": self.location,
            "to_author": self.to_author,
            "is_reply": self.is_reply,
        }


@dataclass(slots=True)
class CommentPage:
    """A page of comments for one post."""

    total: int
    page: int
    total_pages: int
    comments: list[Comment]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "page": self.page,
            "total_pages": self.total_pages,
            "comments": [c.to_dict() for c in self.comments],
        }


@dataclass(slots=True)
class PostPage:
    """A page of posts plus pagination metadata."""

    posts: list[Post]
    page: int = 1
    total: int = 0
    total_pages: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "page": self.page,
            "total": self.total,
            "total_pages": self.total_pages,
            "posts": [p.to_dict() for p in self.posts],
        }


@dataclass(slots=True)
class Topic:
    """A hot discussion subject/topic."""

    id: str
    uuid: str
    name: str
    moments: int = 0
    url: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "uuid": self.uuid,
            "name": self.name,
            "moments": self.moments,
            "url": self.url,
        }


@dataclass(slots=True)
class Creator:
    """A top content creator."""

    id: str
    name: str
    school: str = ""
    url: str = ""
    honor: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "school": self.school,
            "url": self.url,
            "honor": self.honor,
        }


@dataclass(slots=True)
class UnreadSummary:
    """Unread message counters."""

    counts: dict[str, int] = field(default_factory=dict)
    total: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {"total": self.total, "counts": self.counts}


@dataclass(slots=True)
class UserProfile:
    """Public profile of a Nowcoder user."""

    id: str
    nickname: str
    url: str
    education: str = ""
    major: str = ""
    edu_level: str = ""
    live_place: str = ""
    introduction: str = ""
    work_time: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "nickname": self.nickname,
            "url": self.url,
            "education": self.education,
            "major": self.major,
            "edu_level": self.edu_level,
            "live_place": self.live_place,
            "introduction": self.introduction,
            "work_time": self.work_time,
        }
