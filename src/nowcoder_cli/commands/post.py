"""Post browsing commands."""

from __future__ import annotations

import typer

from ..client.api import TAG_IDS, NowcoderAPI
from ..client.content import parse_entity_ref
from ..config import Config
from ..errors import AuthMissingError, NowcoderError
from ..models import EntityRef
from ..utils import last_results
from ..utils.cache import TTLCache
from ..utils.credentials import require_t_cookie
from ..utils.presenter import (
    console,
    emit_json,
    json_envelope,
    render_comments,
    render_creators,
    render_detail,
    render_topics,
)
from ..utils.presenter import render_posts as _render_posts

post_app = typer.Typer(help="浏览、搜索和查看牛客帖子")


def _api(require_auth: bool = True) -> NowcoderAPI:
    config = Config.from_env()
    cookie = require_t_cookie() if require_auth else None
    return NowcoderAPI(config, t_cookie=cookie, cache=TTLCache(config.cache_dir / "api", config.cache_ttl_seconds))


def _resolve_target(raw: str) -> str:
    """允许直接用上次结果的序号，例如 `post view 3`。"""
    text = raw.strip().lstrip("#")
    if text.isdigit() and len(text) <= 2:
        resolved = last_results.resolve(Config.from_env().config_dir, int(text))
        if resolved:
            console.print(f"[dim]序号 {text} → {resolved}[/dim]")
            return resolved
    return raw


def _render_page_hint(result) -> None:
    if result.total_pages > 1:
        console.print(
            f"[dim]第 {result.page}/{result.total_pages} 页 · 共 {result.total} 条"
            f"（--page {result.page + 1} 看下一页）[/dim]"
        )


def _handle_error(exc: NowcoderError, json_output: bool) -> None:
    if json_output:
        emit_json({"error": str(exc), "error_type": type(exc).__name__})
    else:
        console.print(f"[red]错误:[/red] {exc}")
    raise typer.Exit(code=exc.exit_code)


@post_app.command("list")
def list_posts(
    tag: str = typer.Option("面经", "--tag", help=f"分类: {', '.join(TAG_IDS)}"),
    limit: int = typer.Option(15, "--limit", min=1, max=50),
    page: int = typer.Option(1, "--page", min=1, help="页码"),
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    """按分类浏览帖子列表（支持 --page 翻页）。"""
    try:
        result = _api().list_posts(tag=tag, limit=limit, page=page)
        last_results.save(Config.from_env().config_dir, result.posts, source=f"list:{tag}")
        if json_output:
            emit_json(
                json_envelope(
                    [p.to_dict() for p in result.posts],
                    tag=tag,
                    page=result.page,
                    total=result.total,
                    total_pages=result.total_pages,
                )
            )
        else:
            _render_posts(result.posts, title=f"{tag} · 最新帖子")
            _render_page_hint(result)
    except NowcoderError as exc:
        _handle_error(exc, json_output)


@post_app.command("search")
def search_posts(
    query: str = typer.Argument(..., help="搜索关键词（尽量连写，如 字节跳动AI面经）"),
    limit: int = typer.Option(10, "--limit", min=1, max=50),
    page: int = typer.Option(1, "--page", min=1, help="页码"),
    tag: str | None = typer.Option(
        None, "--tag", help=f"限定分类: {', '.join(TAG_IDS)}（显著提升相关性）"
    ),
    order: str = typer.Option(
        "relevance", "--order", help="排序: relevance（相关）| latest（最新）"
    ),
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    """关键词搜索帖子（支持 --tag 分类过滤与 --page 翻页）。"""
    try:
        if order not in ("relevance", "latest"):
            from ..errors import ArgumentError

            raise ArgumentError("--order must be relevance or latest")
        # Nowcoder 的多词搜索对空格敏感，带空格的查询相关性会明显下降。
        if " " in query.strip() and not json_output:
            console.print(
                "[yellow]提示:[/yellow] 牛客搜索对空格敏感，"
                "建议连写关键词（如 [bold]字节跳动AI面经[/bold] 而非 [dim]字节 AI 面经[/dim]）。"
            )
        result = _api().search(query=query, limit=limit, page=page, tag=tag, order=order)
        last_results.save(Config.from_env().config_dir, result.posts, source=f"search:{query}")
        if json_output:
            emit_json(
                json_envelope(
                    [p.to_dict() for p in result.posts],
                    query=query,
                    tag=tag,
                    order=order,
                    page=result.page,
                    total=result.total,
                    total_pages=result.total_pages,
                )
            )
        else:
            title = f"搜索: {query}" + (f" · {tag}" if tag else "")
            _render_posts(result.posts, title=title)
            _render_page_hint(result)
    except NowcoderError as exc:
        _handle_error(exc, json_output)


@post_app.command("view")
def view_post(
    target: str | None = typer.Argument(None, help="序号(如 3) / 数字 ID / UUID / URL，不传则交互选择"),
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    """查看帖子正文。"""
    try:
        api = _api()
        ref: EntityRef | None = None
        if target:
            ref = parse_entity_ref(_resolve_target(target))
        else:
            # Interactive selection from recent experience posts.
            import questionary

            posts = api.list_posts(tag="面经", limit=15).posts
            if not posts:
                console.print("[yellow]没有可选帖子[/yellow]")
                return
            choices = [f"{p.rank:>2}. [{p.post_type}] {p.title[:60]}" for p in posts]
            picked = questionary.select("选择要查看的帖子:", choices=choices).ask()
            if not picked:
                return
            index = int(picked.split(".", 1)[0].strip()) - 1
            ref = parse_entity_ref(posts[index].id)
        detail = api.detail(ref)
        if json_output:
            emit_json(json_envelope([detail.to_dict()]))
        else:
            render_detail(detail)
    except NowcoderError as exc:
        _handle_error(exc, json_output)
    except (ValueError, IndexError):
        _handle_error(AuthMissingError("无效的交互选择"), json_output)


@post_app.command("hot")
def hot_posts(
    limit: int = typer.Option(10, "--limit", min=1, max=50),
    search: bool = typer.Option(
        False, "--search", help="交互选择一个热搜词并直接搜索相关帖子"
    ),
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    """查看牛客热搜榜（免登录）。热搜项是关键词，用 --search 搜索它。"""
    try:
        api = _api(require_auth=False)
        posts = api.hot_search(limit=limit)
        if search:
            import questionary

            if not posts:
                console.print("[yellow]没有热搜词[/yellow]")
                return
            choices = [f"{p.rank:>2}. {p.title}" for p in posts]
            picked = questionary.select("选择热搜词:", choices=choices).ask()
            if not picked:
                return
            index = int(picked.split(".", 1)[0].strip()) - 1
            keyword = posts[index].title
            result = _api().search(query=keyword, limit=10)
            if json_output:
                emit_json(
                    json_envelope(
                        [p.to_dict() for p in result.posts],
                        query=keyword,
                        page=result.page,
                        total=result.total,
                        total_pages=result.total_pages,
                    )
                )
            else:
                console.print(f"[dim]热搜词: [bold]{keyword}[/bold][/dim]")
                _render_posts(result.posts, title=f"搜索: {keyword}")
                _render_page_hint(result)
            return
        if json_output:
            emit_json(json_envelope([p.to_dict() for p in posts]))
        else:
            _render_posts(posts, title="牛客热搜（关键词，可用 --search 搜索）")
    except NowcoderError as exc:
        _handle_error(exc, json_output)


@post_app.command("trending")
def trending_posts(
    limit: int = typer.Option(10, "--limit", min=1, max=50),
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    """查看热门帖子（免登录）。"""
    try:
        posts = _api(require_auth=False).trending(limit=limit)
        last_results.save(Config.from_env().config_dir, posts, source="trending")
        if json_output:
            emit_json(json_envelope([p.to_dict() for p in posts]))
        else:
            _render_posts(posts, title="热门帖子")
    except NowcoderError as exc:
        _handle_error(exc, json_output)


@post_app.command("comments")
def post_comments(
    target: str = typer.Argument(..., help="序号(如 3) / 数字 ID / UUID / URL"),
    page: int = typer.Option(1, "--page", min=1, help="页码"),
    limit: int = typer.Option(20, "--limit", min=1, max=100, help="本页最多显示条数"),
    order: str = typer.Option("hot", "--order", help="排序: hot（推荐）| latest（最新）"),
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    """查看帖子评论（只读）。"""
    try:
        if order not in ("hot", "latest"):
            from ..errors import ArgumentError

            raise ArgumentError("--order must be hot or latest")
        ref = parse_entity_ref(_resolve_target(target))
        api = _api()
        result = api.comments(ref, page=page, limit=limit, order=order)
        if json_output:
            emit_json(json_envelope([], ref=ref.value, **result.to_dict()))
        else:
            render_comments(result)
    except NowcoderError as exc:
        _handle_error(exc, json_output)


@post_app.command("recommend")
def recommend_posts(
    limit: int = typer.Option(15, "--limit", min=1, max=50),
    page: int = typer.Option(1, "--page", min=1),
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    """推荐流（免登录）。"""
    try:
        result = _api(require_auth=False).recommend(limit=limit, page=page)
        last_results.save(Config.from_env().config_dir, result.posts, source="recommend")
        if json_output:
            emit_json(
                json_envelope(
                    [p.to_dict() for p in result.posts],
                    page=result.page,
                    total=result.total,
                    total_pages=result.total_pages,
                )
            )
        else:
            _render_posts(result.posts, title="推荐流")
            _render_page_hint(result)
    except NowcoderError as exc:
        _handle_error(exc, json_output)


@post_app.command("topics")
def hot_topics(
    limit: int = typer.Option(10, "--limit", min=1, max=50),
    query: str = typer.Option("", "--query", help="话题关键词过滤"),
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    """热议话题。"""
    try:
        topics = _api().topics(limit=limit, query=query)
        if json_output:
            emit_json(json_envelope([t.to_dict() for t in topics]))
        else:
            render_topics(topics)
    except NowcoderError as exc:
        _handle_error(exc, json_output)


@post_app.command("creators")
def top_creators(
    limit: int = typer.Option(10, "--limit", min=1, max=50),
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    """创作者榜。"""
    try:
        creators = _api().creators(limit=limit)
        if json_output:
            emit_json(json_envelope([c.to_dict() for c in creators]))
        else:
            render_creators(creators)
    except NowcoderError as exc:
        _handle_error(exc, json_output)
