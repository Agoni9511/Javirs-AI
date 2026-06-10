"""保存 MCP 工具返回的图片，供聊天 UI 通过 /api/media 访问。"""

from __future__ import annotations

import base64
import re
import uuid
from pathlib import Path

_MEDIA_DIR = Path(__file__).resolve().parents[2] / "data" / "chat-media"
_EXT_BY_MIME = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
}

_EXT_TO_MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}

_AUDIO_EXT = ".mp3"
_AUDIO_MIME = "audio/mpeg"

_ALLOWED_MIMES = frozenset(_EXT_BY_MIME.keys())


def guess_image_mime(
    data: bytes,
    content_type: str = "",
    filename: str = "",
) -> str:
    """从 Content-Type、扩展名或文件头推断 MIME（兼容 Windows 空 type）。"""
    ct = (content_type or "").split(";")[0].strip().lower()
    if ct in ("image/jpg", "image/pjpeg", "image/x-png"):
        ct = {"image/jpg": "image/jpeg", "image/pjpeg": "image/jpeg", "image/x-png": "image/png"}[ct]
    if ct in _ALLOWED_MIMES:
        return ct

    ext = Path(filename).suffix.lower()
    if ext in _EXT_TO_MIME:
        return _EXT_TO_MIME[ext]

    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"

    return ""


def save_image(data: bytes, mime_type: str = "image/png") -> str:
    """写入磁盘，返回 API 相对路径，如 /api/media/abc.png。"""
    ext = _EXT_BY_MIME.get(mime_type.lower(), ".png")
    name = f"{uuid.uuid4().hex}{ext}"
    dest = _MEDIA_DIR / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return f"/api/media/{name}"


def save_audio(data: bytes, mime_type: str = _AUDIO_MIME) -> str:
    """保存 TTS 音频，返回 /api/media/xxx.mp3 或 .wav。"""
    ext = _AUDIO_EXT
    if data.startswith(b"RIFF"):
        ext = ".wav"
        mime_type = "audio/wav"
    elif mime_type.lower() not in (_AUDIO_MIME, "audio/mp3"):
        mime_type = _AUDIO_MIME
    name = f"{uuid.uuid4().hex}{ext}"
    dest = _MEDIA_DIR / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return f"/api/media/{name}"


def save_image_base64(data_b64: str, mime_type: str = "image/png") -> str:
    raw = data_b64.strip()
    if raw.startswith("data:"):
        m = re.match(r"data:([^;]+);base64,(.+)", raw, re.DOTALL)
        if m:
            mime_type = m.group(1)
            raw = m.group(2)
    return save_image(base64.b64decode(raw), mime_type)


def media_file_path(filename: str) -> Path | None:
    if not re.fullmatch(r"[a-f0-9]{32}\.(png|jpe?g|webp|gif|mp3)", filename, re.I):
        return None
    path = (_MEDIA_DIR / filename).resolve()
    try:
        path.relative_to(_MEDIA_DIR.resolve())
    except ValueError:
        return None
    return path if path.is_file() else None


_MEDIA_URL_RE = re.compile(
    r"/api/media/([a-f0-9]{32}\.(?:png|jpe?g|webp|gif))",
    re.I,
)


def _mime_for_path(path: Path) -> str:
    ext = path.suffix.lower()
    for mime, suffix in _EXT_BY_MIME.items():
        if suffix == ext:
            return mime
    return "image/png"


def resolve_image_ref(ref: str) -> tuple[bytes, str]:
    """解析聊天 media URL、文件名或本机图片路径，返回 (bytes, mime)。"""
    raw = ref.strip().strip('"')
    if not raw:
        raise ValueError("请提供 imageUrl 或 filename")

    m = _MEDIA_URL_RE.search(raw)
    if m:
        filename = m.group(1)
    elif re.fullmatch(r"[a-f0-9]{32}\.(png|jpe?g|webp|gif)", raw, re.I):
        filename = raw
    else:
        filename = None

    if filename:
        path = media_file_path(filename)
        if not path:
            raise ValueError(f"找不到媒体文件: {filename}")
        return path.read_bytes(), _mime_for_path(path)

    path = Path(raw)
    if path.is_file():
        return path.read_bytes(), _mime_for_path(path)

    raise ValueError(
        f"无法解析图片引用: {raw}（可用 /api/media/xxx.png 或截图工具返回的 URL）"
    )
