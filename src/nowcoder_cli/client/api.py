"""High-level Nowcoder API operations built on the HTTP gateway."""

from __future__ import annotations

from typing import Any

from ..config import Config
from ..models import (
    AuthStatus,
    CommentPage,
    Creator,
    EntityRef,
    Post,
    PostDetail,
    PostPage,
    Topic,
    UnreadSummary,
    UserProfile,
)
from ..utils.cache import TTLCache
from .content import project_comments, project_detail, project_posts
from .http import HttpClient

API = "https://gw-c.nowcoder.com/api/sparta"

TAG_IDS = {
    "面经": 818,
    "内推": 861,
    "薪资": 858,
}


class NowcoderAPI:
    def __init__(self, config: Config, t_cookie: str | None = None, cache: TTLCache | None = None, uid: str | None = None):
        self.config = config
        self.http = HttpClient(config, t_cookie=t_cookie)
        self.cache = cache or TTLCache(config.cache_dir / "api", config.cache_ttl_seconds)
        self.t_cookie = t_cookie
        self.uid = uid

    def _cache_key(self, *parts: Any) -> str:
        identity = "auth" if self.t_cookie else "anon"
        return "|".join([identity, "v1", *(str(p) for p in parts)])

    def whoami(self, uid: str | None = None) -> AuthStatus:
        """Validate the cookie and resolve the current user via the profile API."""
        from ..errors import AuthInvalidError, AuthMissingError

        if not self.t_cookie:
            raise AuthMissingError("No credential configured")
        uid = uid or getattr(self, "uid", None)
        if not uid:
            raise AuthInvalidError(
                "No user id available. Re-login with --with-cookie and paste the full "
                "cookie line including uid=..."
            )
        payload = self.http.request_json("GET", f"{API}/user/profile/{uid}", auth=True)
        data = payload.get("data") or {}
        return AuthStatus(
            authenticated=True,
            user_id=str(data.get("id") or uid),
            nickname=data.get("nickname") or "",
            profile_url=f"https://www.nowcoder.com/users/{uid}",
        )

    def hot_search(self, limit: int = 10) -> list[Post]:
        key = self._cache_key("hot", limit)
        cached = self.cache.get(key)
        if cached is not None:
            return [_post_from_dict(d) for d in cached]
        payload = self.http.request_json("GET", f"{API}/hot-search/hot-content", auth=False)
        rows = (payload.get("data") or {}).get("hotQuery") or []
        posts = []
        for i, row in enumerate(rows[:limit], 1):
            from ..models import Author

            posts.append(
                Post(
                    rank=i,
                    post_type="keyword",
                    id=str(row.get("query") or row.get("rank", i)),
                    uuid="",
                    entity_id="",
                    url="",
                    title=row.get("query") or "",
                    author=Author(),
                    content="",
                    likes=_num(row.get("hotValue")),
                    comments=0,
                    views=0,
                    time="",
                    source="hot",
                )
            )
        self.cache.set(key, [p.to_dict() for p in posts])
        return posts

    def trending(self, limit: int = 10) -> list[Post]:
        payload = self.http.request_json("GET", f"{API}/hot-search/top-hot-pc", auth=False)
        rows = (payload.get("data") or {}).get("result") or []
        from ..models import Author

        posts = []
        for i, row in enumerate(rows[:limit], 1):
            # top-hot-pc rows are content posts: the numeric `id` is the
            # round-trippable detail id (entityType 8); `uuid` is metadata and
            # must NOT be used with moment-data/detail. Verified via DevTools.
            numeric_id = str(row.get("id") or "")
            posts.append(
                Post(
                    rank=i,
                    post_type="content",
                    id=numeric_id or str(i),
                    uuid=str(row.get("uuid") or ""),
                    entity_id=numeric_id,
                    url=f"https://www.nowcoder.com/discuss/{numeric_id}" if numeric_id else "",
                    title=row.get("title") or "",
                    author=Author(),
                    content="",
                    # top-hot-pc only returns a heat value; comment/view counts
                    # are unavailable, so use -1 to signal "unknown" rather
                    # than a misleading 0.
                    likes=_num(row.get("hotValueFromDolphin")),
                    comments=-1,
                    views=-1,
                    time="",
                    source="trending",
                )
            )
        return posts

    def list_posts(self, tag: str, limit: int, page: int = 1) -> PostPage:
        tag_id = TAG_IDS.get(tag)
        if tag_id is None:
            from ..errors import ArgumentError

            raise ArgumentError(f"Unknown tag {tag!r}. Choose from: {', '.join(TAG_IDS)}")
        url = (
            f"{API}/home/tab/content?tabId={tag_id}&categoryType=1"
            f"&pageNo={page}&pageSize={min(limit, 50)}"
        )
        key = self._cache_key("list", tag, limit, page)
        cached = self.cache.get(key)
        if cached is not None:
            return _page_from_dict(cached)
        payload = self.http.request_json("GET", url, auth=True)
        data = payload.get("data") or {}
        posts = project_posts(data.get("records") or [], source=tag, limit=limit)
        result = PostPage(
            posts=posts,
            page=_num(data.get("current"), page) or page,
            total=_num(data.get("total")),
            total_pages=_num(data.get("totalPage")),
        )
        self.cache.set(key, result.to_dict())
        return result

    def search(
        self,
        query: str,
        limit: int,
        page: int = 1,
        tag: str | None = None,
        order: str = "relevance",
    ) -> PostPage:
        """Keyword search.

        ``tag`` narrows results to a category (面经/内推/薪资), which markedly
        improves precision for queries like "字节跳动AI面经".
        ``order`` is "relevance" (default) or "latest".
        """
        tag_payload: list[dict[str, Any]] = []
        if tag:
            tag_id = TAG_IDS.get(tag)
            if tag_id is None:
                from ..errors import ArgumentError

                raise ArgumentError(
                    f"Unknown tag {tag!r}. Choose from: {', '.join(TAG_IDS)}"
                )
            tag_payload = [{"name": tag, "id": tag_id, "count": None}]
        body = {
            "type": "all",
            "query": query,
            "page": page,
            "tag": tag_payload,
            "order": "create" if order == "latest" else "",
            "gioParams": {"searchFrom_var": "顶部导航栏", "searchEnter_var": "主站"},
        }
        key = self._cache_key("search", query, limit, page, tag, order)
        cached = self.cache.get(key)
        if cached is not None:
            return _page_from_dict(cached)
        payload = self.http.request_json("POST", f"{API}/pc/search", json_body=body, auth=True)
        data = payload.get("data") or {}
        posts = project_posts(data.get("records") or [], source="search", limit=limit)
        result = PostPage(
            posts=posts,
            page=_num(data.get("current"), page) or page,
            total=_num(data.get("total")),
            total_pages=_num(data.get("totalPage")),
        )
        self.cache.set(key, result.to_dict())
        return result

    def recommend(self, limit: int = 15, page: int = 1) -> PostPage:
        """Recommended feed (works anonymously)."""
        url = f"{API}/home/recommend?page={page}&size={min(limit, 50)}"
        key = self._cache_key("recommend", limit, page)
        cached = self.cache.get(key)
        if cached is not None:
            return _page_from_dict(cached)
        payload = self.http.request_json("GET", url, auth=False)
        data = payload.get("data") or {}
        posts = project_posts(data.get("records") or [], source="recommend", limit=limit)
        result = PostPage(
            posts=posts,
            page=_num(data.get("current"), page) or page,
            total=_num(data.get("total")),
            total_pages=_num(data.get("totalPage")),
        )
        self.cache.set(key, result.to_dict())
        return result

    def unread(self) -> UnreadSummary:
        """Unread message summary."""

        payload = self.http.request_json("GET", f"{API}/message/pc/unread/detail", auth=True)
        data = payload.get("data") or {}
        counts: dict[str, int] = {}
        for name, value in data.items():
            if isinstance(value, dict) and "unreadCount" in value:
                counts[name] = _num(value.get("unreadCount"))
        total = _num((data.get("total") or {}).get("unreadCount")) or sum(counts.values())
        return UnreadSummary(counts=counts, total=total)

    def topics(self, limit: int = 10, query: str = "") -> list[Topic]:
        """Recent / hot discussion topics."""
        from urllib.parse import quote

        url = f"{API}/subject/recent-subject?entityType=74&limit={min(limit, 50)}&query={quote(query)}"
        key = self._cache_key("topics", limit, query)
        cached = self.cache.get(key)
        if cached is not None:
            return [Topic(**t) for t in cached]
        payload = self.http.request_json("GET", url, auth=True)
        rows = (payload.get("data") or {}).get("result") or []
        topics = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            uuid = str(row.get("uuid") or "")
            topics.append(
                Topic(
                    id=str(row.get("id") or ""),
                    uuid=uuid,
                    name=str(row.get("content") or ""),
                    moments=_num(row.get("momentCount")),
                    url=f"https://www.nowcoder.com/feed/subject?uuid={uuid}" if uuid else "",
                )
            )
        self.cache.set(key, [t.to_dict() for t in topics])
        return topics

    def creators(self, limit: int = 10) -> list[Creator]:
        """Top content creators leaderboard."""
        payload = self.http.request_json("GET", f"{API}/content/creator/top-list", auth=True)
        rows = (payload.get("data") or {}).get("result") or []
        creators = []
        for row in rows[:limit]:
            if not isinstance(row, dict):
                continue
            user = row.get("userBrief") or {}
            if not isinstance(user, dict):
                user = {}
            uid = str(user.get("userId") or "")
            creators.append(
                Creator(
                    id=uid,
                    name=str(user.get("nickname") or ""),
                    school=str(user.get("educationInfo") or ""),
                    url=f"https://www.nowcoder.com/users/{uid}" if uid else "",
                    honor=str(user.get("honorLevelName") or ""),
                )
            )
        return creators

    def user_profile(self, uid: str) -> UserProfile:
        """Public profile of a user."""
        key = self._cache_key("profile", uid)
        cached = self.cache.get(key)
        if cached is not None:
            return UserProfile(**cached)
        payload = self.http.request_json("GET", f"{API}/user/profile/{uid}", auth=True)
        data = payload.get("data") or {}
        profile = UserProfile(
            id=str(data.get("id") or uid),
            nickname=str(data.get("nickname") or ""),
            url=f"https://www.nowcoder.com/users/{uid}",
            education=str(data.get("educationInfo") or ""),
            major=str(data.get("schoolMajor") or ""),
            edu_level=str(data.get("eduLevel") or ""),
            live_place=str(data.get("livePlace") or ""),
            introduction=str(data.get("introduction") or ""),
            work_time=str(data.get("workTime") or ""),
        )
        self.cache.set(key, profile.to_dict())
        return profile

    def detail(self, ref: EntityRef, use_cache: bool = True) -> PostDetail:
        endpoint = "content-data" if ref.kind == "content" else "moment-data"
        url = f"{API}/detail/{endpoint}/detail/{ref.value}"
        key = self._cache_key("detail", ref.kind, ref.value)
        if use_cache:
            cached = self.cache.get(key)
            if cached is not None:
                return _detail_from_dict(cached)
        payload = self.http.request_json("GET", url, auth=True)
        data = payload.get("data")
        if not isinstance(data, dict):
            from ..errors import NotFoundError

            raise NotFoundError("Post not found or unavailable")
        detail = project_detail(data, ref)
        self.cache.set(key, detail.to_dict())
        return detail

    def comments(
        self,
        ref: EntityRef,
        page: int = 1,
        limit: int = 20,
        order: str = "hot",
        use_cache: bool = True,
    ) -> CommentPage:
        """Read comments for a post (read-only).

        entityType is 250 for a content post; moment posts need the numeric
        entity id which the detail payload provides via ``entity_id``.
        """

        entity_id = ref.value
        entity_type = 250
        if ref.kind == "moment":
            # moment comments key off the numeric entity id and entityType 74
            detail = self.detail(ref, use_cache=use_cache)
            entity_id = detail.entity_id or ref.value
            entity_type = 74
        sort = 1 if order == "latest" else 2
        url = (
            f"{API}/comment/list-by-page?entityId={entity_id}&entityType={entity_type}"
            f"&order={sort}&pageNo={page}&toCommentId=0"
        )
        key = self._cache_key("comments", ref.kind, entity_id, page, limit, order)
        if use_cache:
            cached = self.cache.get(key)
            if cached is not None:
                return _comment_page_from_dict(cached)
        payload = self.http.request_json("GET", url, auth=True)
        page_obj = project_comments(payload, page=page)
        if limit and len(page_obj.comments) > limit:
            page_obj.comments = page_obj.comments[:limit]
        self.cache.set(key, page_obj.to_dict())
        return page_obj


def _num(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _page_from_dict(d: dict[str, Any]) -> PostPage:
    return PostPage(
        posts=[_post_from_dict(p) for p in d.get("posts") or []],
        page=d.get("page", 1),
        total=d.get("total", 0),
        total_pages=d.get("total_pages", 0),
    )


def _post_from_dict(d: dict[str, Any]) -> Post:
    from ..models import Author

    author = d.get("author") or {}
    return Post(
        rank=d.get("rank", 0),
        post_type=d.get("post_type", ""),
        id=d.get("id", ""),
        uuid=d.get("uuid", ""),
        entity_id=d.get("entity_id", ""),
        url=d.get("url", ""),
        title=d.get("title", ""),
        author=Author(
            id=author.get("id", ""),
            name=author.get("name", ""),
            url=author.get("url", ""),
            school=author.get("school", ""),
        ),
        content=d.get("content", ""),
        likes=d.get("likes", 0),
        comments=d.get("comments", 0),
        views=d.get("views", 0),
        time=d.get("time", ""),
        source=d.get("source", ""),
    )


def _detail_from_dict(d: dict[str, Any]) -> PostDetail:
    base = _post_from_dict(d)
    return PostDetail(
        rank=base.rank,
        post_type=base.post_type,
        id=base.id,
        uuid=base.uuid,
        entity_id=base.entity_id,
        url=base.url,
        title=base.title,
        author=base.author,
        content=base.content,
        likes=base.likes,
        comments=base.comments,
        views=base.views,
        time=base.time,
        source=base.source,
        location=d.get("location", ""),
    )


def _comment_page_from_dict(d: dict[str, Any]) -> CommentPage:
    from ..models import Author, Comment

    comments = []
    for c in d.get("comments") or []:
        a = c.get("author") or {}
        comments.append(
            Comment(
                id=c.get("id", ""),
                author=Author(
                    id=a.get("id", ""),
                    name=a.get("name", ""),
                    url=a.get("url", ""),
                    school=a.get("school", ""),
                ),
                content=c.get("content", ""),
                likes=c.get("likes", 0),
                replies=c.get("replies", 0),
                time=c.get("time", ""),
                location=c.get("location", ""),
                to_author=c.get("to_author", ""),
                is_reply=c.get("is_reply", False),
            )
        )
    return CommentPage(
        total=d.get("total", 0),
        page=d.get("page", 1),
        total_pages=d.get("total_pages", 0),
        comments=comments,
    )
