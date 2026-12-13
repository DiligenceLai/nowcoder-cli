"""nowcoder-cli application entry point."""

from __future__ import annotations

import typer

from . import __version__
from .commands.auth import auth_app
from .commands.post import post_app

app = typer.Typer(
    name="nowcoder",
    help="Browse Nowcoder from the terminal",
    no_args_is_help=True,
)
app.add_typer(auth_app, name="auth")
app.add_typer(post_app, name="post")


@app.command("version")
def version() -> None:
    """显示版本号。"""
    typer.echo(f"nowcoder-cli {__version__}")


if __name__ == "__main__":
    app()
