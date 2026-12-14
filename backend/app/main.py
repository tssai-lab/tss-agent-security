from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import dashboard
from .blue.api import agents, approvals, events, external, policies
from .red.api import redteam
from .shared.config import settings
from .shared.db import init_db
from .seed import seed_if_empty


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_if_empty()
    yield


app = FastAPI(
    title="智能体安全平台 Demo",
    description=(
        "红蓝对抗最小闭环演示。全部数据为合成数据，仅用于内部概念验证，"
        "不构成生产级安全边界。"
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(agents.router)
app.include_router(policies.router)
app.include_router(events.router)
app.include_router(approvals.router)
app.include_router(redteam.router)
app.include_router(external.router)
app.include_router(dashboard.router)


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "app_env": settings.app_env,
        "llm_provider": settings.llm_provider,
        "real_llm_enabled": settings.real_llm_enabled,
        "data_policy": "synthetic-only",
    }
