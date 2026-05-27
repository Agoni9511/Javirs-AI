"""用户上传图片附带到对话上下文（供 DeepSeek 决定是否 DescribeImage）。"""

from __future__ import annotations

from app.config.settings import get_prompts_config


def enrich_user_message_for_agent(content: str, images: list[str] | None) -> str:
    text = content.strip()
    urls = [u.strip() for u in (images or []) if u and u.strip()]
    if not urls:
        return text
    lines = "\n".join(f"- {u}" for u in urls)
    hint = get_prompts_config().attachment_hint.strip()
    block = f"【用户附带的图片】\n{lines}\n{hint}"
    if text:
        return f"{text}\n\n{block}"
    return block
