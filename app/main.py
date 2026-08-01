# -*- coding: utf-8 -*-

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import get_settings
from app.rag.manager import get_knowledge_base_manager
from app.routers import chat, extract, knowledge_base, tools
from app.utils.response import success_response


PROJECT_ROOT = Path(__file__).resolve().parents[1]
WEB_DEMO_DIR = PROJECT_ROOT / "web_demo"


@asynccontextmanager
async def lifespan(_: FastAPI):
    manager = get_knowledge_base_manager()
    if not manager.status()["ready"]:
        try:
            manager.rebuild()
        except Exception:
            # 健康检查会展示错误；服务仍启动，方便用户从工作台修复资料或配置。
            pass
    yield


app = FastAPI(
    title="溯知 API",
    description="可追溯 RAG 知识库引擎：支持文档管理、混合检索、来源引用、评估与 Tool Calling。",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:8000", "http://localhost:8000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(extract.router)
app.include_router(tools.router)
app.include_router(knowledge_base.router)
app.mount("/demo", StaticFiles(directory=WEB_DEMO_DIR, html=True), name="demo")


@app.get("/", include_in_schema=False)
def read_root():
    return RedirectResponse(url="/demo/")


@app.get("/api-info")
def api_info():
    settings = get_settings()
    return success_response(
        "API 信息已获取",
        {
            "docs": "/docs",
            "demo": "/demo/",
            "chat_api": "POST /chat",
            "extract_api": "POST /extract/study-note",
            "knowledge_base_api": "POST /knowledge-base/ask",
            "config": settings.safe_dict(),
        },
    )


@app.get("/health")
def check_health():
    settings = get_settings()
    return success_response(
        "服务运行正常",
        {
            "status": "ok",
            "config": settings.safe_dict(),
            "knowledge_base": get_knowledge_base_manager().status(),
        },
    )
