"""Auth command group."""

from __future__ import annotations

import typer
from rich.prompt import Prompt

from ..client.api import NowcoderAPI
from ..config import Config
from ..errors import NowcoderError
from ..utils import credentials
from ..utils.cache import TTLCache
from ..utils.presenter import (
    console,
    emit_json,
    json_envelope,
    render_auth_status,
    render_profile,
    render_unread,
)

auth_app = typer.Typer(help="管理牛客登录凭证")


def _parse_cookie_input(raw: str) -> tuple[str, str | None]:
    """Accept either a full `t=...; uid=...` cookie line or a bare t value."""
    raw = (raw or "").strip()
    cookies = {}
    if "=" in raw:
        for part in raw.split(";"):
            if "=" in part:
                k, _, v = part.strip().partition("=")
                cookies[k.strip()] = v.strip()
    t = cookies.get("t") or raw
    return t, cookies.get("uid")


@auth_app.command("login")
def login(
    with_cookie: bool = typer.Option(
        False, "--with-cookie", help="交互式粘贴浏览器中的 t Cookie 值"
    ),
    json_output: bool = typer.Option(False, "--json", help="输出 JSON"),
) -> None:
    """Login by importing the minimal `t` session cookie."""
    try:
        if not with_cookie:
            console.print(
                "[yellow]请使用 --with-cookie 导入登录态。[/yellow]\n"
                "在浏览器开发者工具 → Application → Cookies → nowcoder.com 中找到名为 "
                "[bold]t[/bold] 的 Cookie，复制其值后粘贴到下方。"
            )
            raise typer.Exit(code=2)
        value = Prompt.ask(
            "请粘贴 Cookie（推荐整行 `t=...; uid=...`，或仅 t 的值）", password=True
        ).strip()
        t_value, uid = _parse_cookie_input(value)
        credentials.save_t_cookie(t_value)
        credentials.save_uid(uid)
        config = Config.from_env()
        api = NowcoderAPI(
            config,
            t_cookie=t_value,
            uid=uid,
            cache=TTLCache(config.cache_dir / "api", 0),
        )
        status = api.whoami()
        if json_output:
            emit_json(json_envelope([], status=status.to_dict()))
        else:
            console.print("[green]登录成功，凭证已保存到系统钥匙串。[/green]")
            render_auth_status(status)
    except NowcoderError as exc:
        if json_output:
            emit_json({"error": str(exc), "error_type": type(exc).__name__})
        else:
            console.print(f"[red]错误:[/red] {exc}")
        raise typer.Exit(code=exc.exit_code)


@auth_app.command("status")
def status(
    json_output: bool = typer.Option(False, "--json", help="输出 JSON"),
) -> None:
    """Check whether the stored credential is valid."""
    try:
        config = Config.from_env()
        cookie = credentials.load_t_cookie()
        uid = credentials.load_uid()
        if not cookie:
            from ..models import AuthStatus

            result = AuthStatus(False, detail="未发现本地凭证，请先执行 auth login")
        else:
            api = NowcoderAPI(
                config,
                t_cookie=cookie,
                uid=uid,
                cache=TTLCache(config.cache_dir / "api", 0),
            )
            result = api.whoami()
        if json_output:
            emit_json(json_envelope([], status=result.to_dict()))
        else:
            render_auth_status(result)
    except NowcoderError as exc:
        if json_output:
            emit_json({"error": str(exc), "error_type": type(exc).__name__})
        else:
            console.print(f"[red]错误:[/red] {exc}")
        raise typer.Exit(code=exc.exit_code)


@auth_app.command("logout")
def logout(
    json_output: bool = typer.Option(False, "--json", help="输出 JSON"),
) -> None:
    """Remove the stored credential and API cache."""
    removed = credentials.delete_t_cookie()
    credentials.delete_uid()
    config = Config.from_env()
    TTLCache(config.cache_dir / "api", config.cache_ttl_seconds).clear()
    if json_output:
        emit_json(json_envelope([], removed=removed))
    else:
        console.print(
            "[green]凭证已清除。[/green]" if removed else "[yellow]本地没有凭证。[/yellow]"
        )


def _authed_api() -> NowcoderAPI:
    config = Config.from_env()
    cookie = credentials.require_t_cookie()
    return NowcoderAPI(
        config,
        t_cookie=cookie,
        uid=credentials.load_uid(),
        cache=TTLCache(config.cache_dir / "api", config.cache_ttl_seconds),
    )


@auth_app.command("unread")
def unread(
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    """查看未读消息汇总。"""
    try:
        summary = _authed_api().unread()
        if json_output:
            emit_json(json_envelope([], **summary.to_dict()))
        else:
            render_unread(summary)
    except NowcoderError as exc:
        if json_output:
            emit_json({"error": str(exc), "error_type": type(exc).__name__})
        else:
            console.print(f"[red]错误:[/red] {exc}")
        raise typer.Exit(code=exc.exit_code)


@auth_app.command("profile")
def profile(
    uid: str | None = typer.Argument(None, help="用户 ID，默认当前登录用户"),
    json_output: bool = typer.Option(False, "--json"),
) -> None:
    """查看用户公开资料。"""
    try:
        api = _authed_api()
        target = uid or credentials.load_uid()
        if not target:
            from ..errors import AuthMissingError

            raise AuthMissingError("未指定用户 ID 且本地没有已登录用户信息")
        result = api.user_profile(str(target))
        if json_output:
            emit_json(json_envelope([], profile=result.to_dict()))
        else:
            render_profile(result)
    except NowcoderError as exc:
        if json_output:
            emit_json({"error": str(exc), "error_type": type(exc).__name__})
        else:
            console.print(f"[red]错误:[/red] {exc}")
        raise typer.Exit(code=exc.exit_code)
