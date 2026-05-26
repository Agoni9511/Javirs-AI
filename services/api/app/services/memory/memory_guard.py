from __future__ import annotations

import re

from app.services.memory.models import MemoryCategory, MemoryEntry

CATEGORY_RANGES: dict[MemoryCategory, tuple[int, int]] = {
    "identity": (1, 10),
    "habit": (11, 25),
    "preference": (26, 40),
    "event_recent": (41, 55),
    "event_old": (56, 70),
    "context": (71, 85),
    "style": (11, 30),
    "capability": (31, 50),
    "boundary": (51, 70),
}

SENSITIVE_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|secret|password|passwd|token)\s*[:=]\s*\S+"),
    re.compile(r"(?i)(sk-[a-zA-Z0-9]{20,})"),
    re.compile(r"\b\d{17}[\dXx]\b"),
    re.compile(r"(?i)(身份证|密码|密钥|口令)"),
]


def clamp_priority(category: MemoryCategory, priority: int) -> int:
    lo, hi = CATEGORY_RANGES.get(category, (71, 85))
    return max(lo, min(hi, int(priority)))


def is_sensitive(content: str) -> bool:
    text = content.strip()
    if not text:
        return True
    return any(p.search(text) for p in SENSITIVE_PATTERNS)


def sanitize_entry(entry: MemoryEntry) -> MemoryEntry | None:
    if is_sensitive(entry.content):
        return None
    entry.priority = clamp_priority(entry.category, entry.priority)
    return entry
