from __future__ import annotations

import re

from app.config.settings import get_memory_config
from app.services.memory.episodic_models import EpisodicCategory, EpisodicEpisode
from app.services.memory.episodic_store import episodic_store

_TOKEN_RE = re.compile(r"[\w\u4e00-\u9fff]+", re.UNICODE)

CATEGORY_HINTS: dict[EpisodicCategory, tuple[str, ...]] = {
    "file_open": (
        "打开",
        "文档",
        "文件",
        "查看",
        "编辑",
        "阅读",
        "md",
        "txt",
        "pdf",
        "word",
        "notepad",
        "typora",
    ),
    "app_launch": ("启动", "运行", "打开应用", "软件", "程序", "exe", "launch"),
    "terminal": ("终端", "powershell", "cmd", "命令行", "shell", "脚本"),
    "window_ui": ("窗口", "截图", "桌面", "点击", "切换", "任务栏", "snapshot", "screenshot"),
    "filesystem": ("读取", "写入", "保存", "删除", "复制", "目录", "文件夹", "路径"),
    "wechat": ("微信", "wechat", "消息", "聊天"),
    "daily_ops": (),
    "misc": (),
}


def tokenize_intent(text: str) -> set[str]:
    return {t.lower() for t in _TOKEN_RE.findall(text) if len(t) >= 2}


def infer_categories(intent: str) -> list[EpisodicCategory]:
    tokens = tokenize_intent(intent)
    scored: list[tuple[int, EpisodicCategory]] = []
    for category, hints in CATEGORY_HINTS.items():
        if category in ("daily_ops", "misc"):
            continue
        score = sum(1 for h in hints if h.lower() in tokens or h in intent.lower())
        if score:
            scored.append((score, category))
    scored.sort(key=lambda x: -x[0])
    if scored:
        return [c for _, c in scored[:2]]
    return ["daily_ops"]


def _overlap_score(intent_tokens: set[str], episode: EpisodicEpisode) -> float:
    if not intent_tokens:
        return 0.0
    corpus = " ".join(
        [
            episode.title,
            episode.summary,
            episode.reuse_hint,
            " ".join(episode.tags),
            " ".join(episode.recommended),
            " ".join(episode.anti_patterns),
        ]
    ).lower()
    corpus_tokens = tokenize_intent(corpus)
    if not corpus_tokens:
        return 0.0
    overlap = len(intent_tokens & corpus_tokens)
    return overlap / max(1, min(len(intent_tokens), 8))


def score_episode(
    episode: EpisodicEpisode,
    intent: str,
    intent_tokens: set[str],
    preferred_categories: list[EpisodicCategory],
) -> float:
    score = _overlap_score(intent_tokens, episode)
    if episode.category in preferred_categories:
        score += 1.5
    intent_lower = intent.lower()
    if episode.reuse_hint and any(
        h in intent_lower for h in episode.reuse_hint.replace("，", " ").split()[:6]
    ):
        score += 0.8
    score += min(1.2, episode.use_count * 0.15)
    if episode.success_count > 0:
        score += min(0.8, episode.success_count * 0.1)
    return score


def _char_len(episodes: list[EpisodicEpisode]) -> int:
    return sum(len(e.inject_text()) for e in episodes)


def select_episodes(intent: str) -> list[EpisodicEpisode]:
    cfg = get_memory_config()
    if not cfg.episodic_enabled or not intent.strip():
        return []

    active = episodic_store.active_entries()
    if not active:
        return []

    intent_tokens = tokenize_intent(intent)
    preferred = infer_categories(intent)

    ranked = sorted(
        active,
        key=lambda e: score_episode(e, intent, intent_tokens, preferred),
        reverse=True,
    )

    selected: list[EpisodicEpisode] = []
    for episode in ranked:
        if score_episode(episode, intent, intent_tokens, preferred) < 0.35:
            break
        if len(selected) >= cfg.episodic_inject_max_entries:
            break
        if _char_len(selected) + len(episode.inject_text()) > cfg.episodic_inject_max_chars and selected:
            break
        selected.append(episode)

    return selected


def find_similar_for_reflect(intent: str, limit: int = 5) -> list[EpisodicEpisode]:
    """沉淀前检索已有经验，供 reflector 决定 reuse 或 upsert。"""
    cfg = get_memory_config()
    if not cfg.episodic_enabled or not intent.strip():
        return []

    active = episodic_store.active_entries()
    if not active:
        return []

    intent_tokens = tokenize_intent(intent)
    preferred = infer_categories(intent)
    ranked = sorted(
        active,
        key=lambda e: score_episode(e, intent, intent_tokens, preferred),
        reverse=True,
    )
    return [e for e in ranked[:limit] if score_episode(e, intent, intent_tokens, preferred) >= 0.25]
