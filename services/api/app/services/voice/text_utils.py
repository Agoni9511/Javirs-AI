"""朗读用文本：去 Markdown、按句拆分。"""

from __future__ import annotations

import re

_CODE_FENCE_RE = re.compile(r"```[\s\S]*?```", re.MULTILINE)
_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\([^)]+\)")
_MD_NOISE_RE = re.compile(r"[*_#>|]+")


def markdown_to_plain(text: str) -> str:
    s = text.strip()
    if not s:
        return ""
    s = _CODE_FENCE_RE.sub(" ", s)
    s = _IMAGE_RE.sub(r"\1", s)
    s = _LINK_RE.sub(r"\1", s)
    s = _INLINE_CODE_RE.sub(r"\1", s)
    s = _MD_NOISE_RE.sub("", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def split_sentences(text: str, *, max_chars: int = 200) -> list[str]:
    """按中英文句末与换行拆分；过长单段再按 max_chars 切分。"""
    plain = markdown_to_plain(text)
    if not plain:
        return []

    chunks = re.split(r"(?<=[。！？!?；;])\s*|\n+", plain)
    out: list[str] = []
    for chunk in chunks:
        part = chunk.strip()
        if not part:
            continue
        while len(part) > max_chars:
            out.append(part[:max_chars])
            part = part[max_chars:].strip()
        if part:
            out.append(part)
    return out
