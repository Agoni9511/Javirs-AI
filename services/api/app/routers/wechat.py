from fastapi import APIRouter

from app.services.wechat_poller import wechat_poller

router = APIRouter(tags=["wechat"])


@router.get("/wechat/poller")
def get_wechat_poller_status() -> dict:
    return wechat_poller.status_dict()
