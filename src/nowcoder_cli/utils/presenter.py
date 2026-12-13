"""Presentation layer: Rich for humans, plain dicts for --json."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ..models import AuthStatus, Post, PostDetail

console = Console()


def emit_json(data: Any) -> None:
    """Machine-readable output goes to stdout, clean and versioned."""
    sys_stdout = __import__("sys").stdout
    json.dump(data, sys_stdout, ensure_ascii=False, indent=2)
    sys_stdout.write("\n")


def json_envelope(items: Sequence[dict[str, Any]], **extra: Any) -> dict[str, Any]:
    envelope = {"schema_version": 1, "count": len(items), "items": list(items)}
    envelope.update(extra)
    return envelope


def render_auth_status(status: AuthStatus) -> None:
    if status.authenticated:
        console.print(
            Panel(
                f"[green]已登录[/green]\n"
                f"用户: {status.nickname or '-'} (id: {status.user_id or '-'})\n"
                f"主页: {status.profile_url or '-'}",
                title="牛客认证状态",
            )
        )
    else:
        console.print(
            Panel(
                f"[red]未登录[/red]\n{status.detail or ''}",
                title="牛客认证状态",
            )
        )


def render_posts(posts: Sequence[Post], title: str = "帖子列表") -> None:
    if not posts:
        console.print("[yellow]没有找到内容[/yellow]")
        return
    table = Table(title=title, show_lines=False, expand=True)
    table.add_column("#", style="dim", width=3)
    table.add_column("类型", width=7)
    # 标题占用剩余宽度：单行截断，避免在窄终端被压成竖排。
    table.add_column("标题", ratio=1, no_wrap=True, overflow="ellipsis", min_width=18)
    table.add_column("ID", width=10, no_wrap=True, overflow="ellipsis", style="dim")
    table.add_column("赞", justify="right", width=4)
    table.add_column("评", justify="right", width=3)
    table.add_column("时间", width=10)

    def _metric(value: int) -> str:
        return "-" if value is None or value < 0 else str(value)

    for p in posts:
        table.add_row(
            str(p.rank),
            p.post_type,
            p.title[:60],
            p.id,
            _metric(p.likes),
            _metric(p.comments),
            p.time[:19],
        )
    console.print(table)
    console.print(
        "[dim]提示: 可用序号直接查看，例如 `nowcoder post view "
        f"{posts[0].rank}`[/dim]"
    )


def render_detail(detail: PostDetail) -> None:
    header = (
        f"[bold]{detail.title}[/bold]\n"
        f"作者: {detail.author.name or '-'} | 类型: {detail.post_type} | "
        f"赞 {detail.likes} / 评 {detail.comments} / 浏览 {detail.views}\n"
        f"时间: {detail.time[:19]} | 地点: {detail.location or '-'}\n"
        f"链接: {detail.url}"
    )
    console.print(Panel(header, title="帖子详情"))
    if detail.content:
        # rich.markdown 会引入 markdown-it，仅在真正渲染正文时加载。
        from rich.markdown import Markdown

        console.print(Markdown(detail.content))


def render_comments(page, post_title: str = "") -> None:
    """Render a page of read-only comments."""
    heading = f"评论 · {page.total} 条"
    if post_title:
        heading += f" · {post_title[:40]}"
    if not page.comments:
        console.print(f"[yellow]{heading}（暂无评论）[/yellow]")
        return
    console.print(f"[bold]{heading}[/bold]")
    for c in page.comments:
        meta = f"[dim]{c.author.name or '匿名'}"
        if c.author.school:
            meta += f" · {c.author.school}"
        if c.location:
            meta += f" · {c.location}"
        if c.time:
            meta += f" · {c.time[:19]}"
        meta += "[/dim]"
        console.print(meta)
        body = c.content or ""
        prefix = f"[cyan]回复 @{c.to_author}[/cyan] " if c.is_reply and c.to_author else ""
        console.print(prefix + body.replace("\n", "\n  "))
        stats = f"  [dim]赞 {c.likes}"
        if c.replies:
            stats += f" · 回复 {c.replies}"
        stats += "[/dim]"
        console.print(stats)
        console.print()
    if page.total_pages > 1:
        console.print(f"[dim]第 {page.page}/{page.total_pages} 页[/dim]")


def render_unread(summary) -> None:
    labels = {
        "systemNotice": "系统通知",
        "likeCollect": "赞和收藏",
        "flowerPersonal": "收到小花",
        "commentMessage": "评论",
        "followMessage": "关注",
        "privateMessage": "私信",
        "nowPickJobApply": "职位投递",
        "nowPickInteract": "求职互动",
        "contentCreatorAssistantMessage": "创作助手",
    }
    table = Table(title=f"未读消息 · 共 {summary.total}", show_lines=False)
    table.add_column("类型", width=16)
    table.add_column("未读", justify="right", width=8)
    for key, value in summary.counts.items():
        if value and key != "total":
            table.add_row(labels.get(key, key), str(value))
    console.print(table)


def render_topics(topics) -> None:
    if not topics:
        console.print("[yellow]没有话题[/yellow]")
        return
    table = Table(title="热议话题", show_lines=False, expand=True)
    table.add_column("#", style="dim", width=3)
    table.add_column("话题", ratio=2)
    table.add_column("讨论数", justify="right", width=10)
    for i, t in enumerate(topics, 1):
        table.add_row(str(i), f"#{t.name}", str(t.moments))
    console.print(table)


def render_creators(creators) -> None:
    if not creators:
        console.print("[yellow]没有创作者[/yellow]")
        return
    table = Table(title="创作者榜", show_lines=False, expand=True)
    table.add_column("#", style="dim", width=3)
    table.add_column("昵称", ratio=1)
    table.add_column("学校", width=16)
    table.add_column("等级", width=14)
    for i, c in enumerate(creators, 1):
        table.add_row(str(i), c.name, c.school, c.honor)
    console.print(table)


def render_profile(profile) -> None:
    lines = [f"[bold]{profile.nickname or '-'}[/bold]"]
    if profile.edu_level or profile.education:
        lines.append(f"学历: {profile.edu_level} {profile.education} {profile.major}".strip())
    if profile.work_time:
        lines.append(f"毕业/工作年份: {profile.work_time}")
    if profile.live_place:
        lines.append(f"所在地: {profile.live_place}")
    if profile.introduction:
        lines.append(f"简介: {profile.introduction}")
    lines.append(f"主页: {profile.url}")
    console.print(Panel("\n".join(lines), title="用户资料"))
