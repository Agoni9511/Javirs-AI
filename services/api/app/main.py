import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.settings import get_mcp_config, get_mcp_servers, reload_settings
from app.routers import (
    chat,
    episodes,
    health,
    llm_config,
    mcp,
    media,
    perception,
    tasks,
    vision_config,
    voice,
    wechat,
)
from app.observability.router import router as debug_router
from app.services.mcp_manager import mcp_manager
from app.services.voice import warm_up_voice_async
from app.services.wechat_poller import wechat_poller


async def _warm_up_voice_safely() -> None:
    try:
        await warm_up_voice_async()
    except Exception as exc:
        print(f"[Jarvis] 语音预热失败: {exc}", flush=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    reload_settings()
    mcp_cfg = get_mcp_config()
    servers = get_mcp_servers()
    if mcp_cfg.enabled:
        print(f"[Jarvis] 正在连接 MCP: {list(servers.keys()) or '(仅内置)'}", flush=True)
        await mcp_manager.initialize(
            servers or {},
            builtin_enabled=mcp_cfg.builtin_enabled,
        )
        st = mcp_manager.status()
        print(
            f"[Jarvis] MCP 就绪: connected={st['connected']} tools={st['toolCount']} errors={st['errors']}",
            flush=True,
        )
    await wechat_poller.start()
    asyncio.create_task(_warm_up_voice_safely())
    yield
    await wechat_poller.stop()
    await mcp_manager.shutdown()


app = FastAPI(title="Jarvis API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:1420",
        "http://127.0.0.1:1420",
        "tauri://localhost",
        "https://tauri.localhost",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(chat.router, prefix="/api")
app.include_router(llm_config.router, prefix="/api")
app.include_router(vision_config.router, prefix="/api")
app.include_router(voice.router, prefix="/api")
app.include_router(mcp.router, prefix="/api")
app.include_router(media.router, prefix="/api")
app.include_router(perception.router, prefix="/api")
app.include_router(wechat.router, prefix="/api")
app.include_router(tasks.router, prefix="/api")
app.include_router(episodes.router, prefix="/api")
app.include_router(debug_router, prefix="/api")
