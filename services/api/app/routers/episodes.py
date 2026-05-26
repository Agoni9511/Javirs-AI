from __future__ import annotations

import time
import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.memory.episodic_models import EpisodicCategory, EpisodicEpisode
from app.services.memory.episodic_store import episodic_store

router = APIRouter(tags=["episodes"])


class EpisodeListResponse(BaseModel):
    total: int
    entries: list[dict]


class UpsertEpisodeRequest(BaseModel):
    category: EpisodicCategory = "daily_ops"
    title: str = Field(..., min_length=1, max_length=120)
    summary: str = Field(..., min_length=1, max_length=600)
    reuse_hint: str = Field(default="", alias="reuseHint", max_length=200)
    recommended: list[str] = Field(default_factory=list, max_length=6)
    anti_patterns: list[str] = Field(default_factory=list, alias="antiPatterns", max_length=6)
    tags: list[str] = Field(default_factory=list, max_length=12)

    model_config = {"populate_by_name": True}


class UpdateEpisodeRequest(UpsertEpisodeRequest):
    status: str | None = None


@router.get("/episodes")
def list_episodes(includeArchived: bool = False) -> EpisodeListResponse:
    data = episodic_store.load()
    entries = data.entries if includeArchived else [e for e in data.entries if e.status == "active"]
    entries = sorted(entries, key=lambda e: e.updated_at, reverse=True)
    return EpisodeListResponse(
        total=len(entries),
        entries=[e.model_dump(by_alias=True) for e in entries],
    )


@router.get("/episodes/{episode_id}")
def get_episode(episode_id: str) -> dict:
    entry = episodic_store.get(episode_id)
    if not entry:
        raise HTTPException(404, "经验不存在")
    return entry.model_dump(by_alias=True)


@router.post("/episodes")
def create_episode(body: UpsertEpisodeRequest) -> dict:
    now = int(time.time() * 1000)
    entry = EpisodicEpisode(
        id=str(uuid.uuid4()),
        category=body.category,
        title=body.title.strip(),
        summary=body.summary.strip(),
        reuseHint=body.reuse_hint.strip(),
        recommended=[x.strip() for x in body.recommended if x.strip()],
        antiPatterns=[x.strip() for x in body.anti_patterns if x.strip()],
        tags=[x.strip() for x in body.tags if x.strip()],
        status="active",
        createdAt=now,
        updatedAt=now,
    )
    episodic_store.upsert(entry)
    return entry.model_dump(by_alias=True)


@router.put("/episodes/{episode_id}")
def update_episode(episode_id: str, body: UpdateEpisodeRequest) -> dict:
    existing = episodic_store.get(episode_id)
    if not existing:
        raise HTTPException(404, "经验不存在")

    import time

    existing.category = body.category
    existing.title = body.title.strip()
    existing.summary = body.summary.strip()
    existing.reuse_hint = body.reuse_hint.strip()
    existing.recommended = [x.strip() for x in body.recommended if x.strip()][:6]
    existing.anti_patterns = [x.strip() for x in body.anti_patterns if x.strip()][:6]
    existing.tags = [x.strip() for x in body.tags if x.strip()][:12]
    if body.status in ("active", "archived"):
        existing.status = body.status  # type: ignore[assignment]
    existing.updated_at = int(time.time() * 1000)
    episodic_store.upsert(existing)
    return existing.model_dump(by_alias=True)


@router.delete("/episodes/{episode_id}")
def delete_episode(episode_id: str) -> dict:
    existing = episodic_store.get(episode_id)
    if not existing:
        raise HTTPException(404, "经验不存在")
    episodic_store.archive(episode_id)
    return {"ok": True, "id": episode_id}
