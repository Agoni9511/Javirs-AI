"""用户上传图片附带到对话上下文（供 DeepSeek 决定是否 DescribeImage）。"""

from __future__ import annotations

_ATTACHMENT_HINT = (
    "需要理解画面内容时请调用 builtin__DescribeImage，传入下列 imageUrl；不要凭猜测描述图片。"
)


def enrich_user_message_for_agent(content: str, images: list[str] | None) -> str:
    text = content.strip()
    urls = [u.strip() for u in (images or []) if u and u.strip()]
    if not urls:
        return text
    lines = "\n".join(f"- {u}" for u in urls)
    block = f"【用户附带的图片】\n{lines}\n{_ATTACHMENT_HINT}"
    if text:
        return f"{text}\n\n{block}"
    return block
