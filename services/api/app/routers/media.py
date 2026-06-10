from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.services.media_store import (
    guess_image_mime,
    media_file_path,
    save_image,
)

router = APIRouter(tags=["media"])

_MAX_UPLOAD_BYTES = 10 * 1024 * 1024

_MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".mp3": "audio/mpeg",
}

@router.post("/media/upload")
async def upload_media(file: UploadFile = File(...)) -> dict[str, str]:
    """上传图片供对话附带，返回 /api/media/{filename}。"""
    data = await file.read()
    if not data:
        raise HTTPException(400, "空文件")
    if len(data) > _MAX_UPLOAD_BYTES:
        raise HTTPException(400, f"图片不能超过 {_MAX_UPLOAD_BYTES // (1024 * 1024)}MB")

    mime = guess_image_mime(data, file.content_type or "", file.filename or "")
    if not mime:
        raise HTTPException(
            400,
            "仅支持 PNG / JPEG / WebP / GIF。"
            f"（Content-Type: {file.content_type or '无'}，文件名: {file.filename or '无'}）",
        )
    url = save_image(data, mime)
    return {"url": url}


@router.get("/media/{filename}")
def get_media(filename: str) -> FileResponse:
    path = media_file_path(filename)
    if not path:
        raise HTTPException(404, "文件不存在")
    return FileResponse(path, media_type=_MIME.get(path.suffix.lower(), "application/octet-stream"))
