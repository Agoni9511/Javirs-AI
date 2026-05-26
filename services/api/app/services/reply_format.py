"""助手回复文本规范化（前端为纯文本，非 Markdown 渲染）。"""

from __future__ import annotations

import re

_BOLD = re.compile(r"\*\*(.+?)\*\*")
_UNDERLINE = re.compile(r"__(.+?)__")
_HEADING = re.compile(r"^#{1,6}\s+", re.MULTILINE)
_BULLET = re.compile(r"^[\-\*•]\s+", re.MULTILINE)


def normalize_assistant_reply(text: str) -> str:
    if not text:
        return text
    out = text.strip()
    out = _BOLD.sub(r"\1", out)
    out = _UNDERLINE.sub(r"\1", out)
    out = _HEADING.sub("", out)
    out = _BULLET.sub("", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()
