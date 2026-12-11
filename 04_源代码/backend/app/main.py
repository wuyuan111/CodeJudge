"""CodeJudge 主入口"""
# ============================================================
# 允许直接运行本文件（PyCharm 中点击文件旁的运行按钮）
# 正常启动请使用 backend/run.py 或 uvicorn app.main:app
# ============================================================
if __name__ == "__main__" and __package__ in (None, ""):
    import os as _os
    import sys as _sys

    _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
    print("提示：本文件是项目模块，不支持单独运行。")
    print("请在 backend 目录执行： uv run run.py")
    raise SystemExit(0)

import logging
import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import HOST, PORT
from .routers import admin, ai, ai_import, problem, solution, user_auth

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="CodeJudge 编程刷题平台",
    description="在线判题 · 题解社区 · AI 辅助",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(user_auth.router)
app.include_router(problem.router)
app.include_router(solution.router)
app.include_router(ai.router)
app.include_router(admin.router)
app.include_router(ai_import.router)

# 前端静态资源
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
USER_WEB = os.path.join(BASE_DIR, "frontend", "user-web")
ADMIN_WEB = os.path.join(BASE_DIR, "frontend", "admin-web")

if os.path.isdir(USER_WEB):
    app.mount("/assets/user", StaticFiles(directory=USER_WEB), name="user-web")
if os.path.isdir(ADMIN_WEB):
    app.mount("/assets/admin", StaticFiles(directory=ADMIN_WEB), name="admin-web")


@app.get("/", include_in_schema=False)
async def root():
    index = os.path.join(USER_WEB, "index.html")
    if os.path.isfile(index):
        return FileResponse(index)
    return JSONResponse({"code": 200, "message": "CodeJudge API", "docs": "/docs"})


@app.get("/admin", include_in_schema=False)
@app.get("/admin/", include_in_schema=False)
async def admin_page():
    index = os.path.join(ADMIN_WEB, "index.html")
    if os.path.isfile(index):
        return FileResponse(index)
    return JSONResponse({"code": 404, "message": "后台页面未找到"})


@app.get("/api/health", summary="健康检查", tags=["系统"])
async def health():
    return {"code": 200, "message": "服务运行正常", "data": {"status": "ok"}}


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    logger.warning("参数校验失败: %s", exc.errors())
    return JSONResponse(status_code=200,
                        content={"code": 400, "message": "参数校验失败", "data": exc.errors()})


@app.exception_handler(Exception)
async def global_handler(request: Request, exc: Exception):
    logger.error("未捕获异常: %s -> %s", request.url, exc, exc_info=True)
    return JSONResponse(status_code=200,
                        content={"code": 500, "message": f"服务器异常：{exc}", "data": None})

