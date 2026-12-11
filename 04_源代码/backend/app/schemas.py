"""通用响应模型"""
from typing import Any
from pydantic import BaseModel


class ApiResponse(BaseModel):
    code: int = 200
    message: str = "操作成功"
    data: Any = None


# ============================================================
# 支持直接运行本文件（PyCharm 中点击文件旁的运行按钮）
# 正常启动请使用 run.py 或 uvicorn app.main:app
# ============================================================
if __name__ == "__main__" and __package__ is None:
    import os
    import sys

    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    print("提示：请勿直接运行路由模块。")
    print("请在 backend 目录执行：uv run run.py")
    raise SystemExit(0)
