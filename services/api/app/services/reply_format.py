"""助手回复文本规范化。桌面对话保留 Markdown；微信等纯文本通道可剥离格式。"""

from __future__ import annotations

import re

_BOLD = re.compile(r"\*\*(.+?)\*\*")
_UNDERLINE = re.compile(r"__(.+?)__")
_HEADING = re.compile(r"^#{1,6}\s+", re.MULTILINE)
_BULLET = re.compile(r"^[\-\*•]\s+", re.MULTILINE)


def _strip_markdown(text: str) -> str:
    out = text.strip()
    out = _BOLD.sub(r"\1", out)
    out = _UNDERLINE.sub(r"\1", out)
    out = _HEADING.sub("", out)
    out = _BULLET.sub("", out)
    return out


def normalize_assistant_reply(text: str, *, plain_text: bool = False) -> str:
    if not text:
        return text
    out = text.strip()
    if plain_text:
        out = _strip_markdown(out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()
