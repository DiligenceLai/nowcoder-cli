"""HTML-to-Markdown cleaning for Nowcoder rich text."""

from __future__ import annotations

import html
import re


def _soup(raw_html: str):
    # bs4 仅在真正解析正文时才导入，避免拖慢 CLI 启动。
    from bs4 import BeautifulSoup

    return BeautifulSoup(raw_html, "html.parser")


def html_to_markdown(raw_html: str | None) -> str:
    """Clean Nowcoder rich text into terminal-safe plain text / light markdown."""
    if not raw_html:
        return ""
    soup = _soup(raw_html)
    for tag in soup(["script", "style"]):
        tag.decompose()
    for img in soup.find_all("img"):
        src = img.get("src") or img.get("data-src") or ""
        alt = img.get("alt") or "表情"
        img.replace_with(f" [图片:{alt}{(' ' + src) if src else ''}] ")
    text = soup.get_text("\n")
    text = html.unescape(text).replace("\xa0", " ")
    # Strip ANSI/control sequences that could be injected through content.
    text = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    lines = [line.strip() for line in text.splitlines()]
    result: list[str] = []
    blank = False
    for line in lines:
        if not line:
            if not blank:
                result.append("")
                blank = True
            continue
        result.append(line)
        blank = False
    return "\n".join(result).strip()
