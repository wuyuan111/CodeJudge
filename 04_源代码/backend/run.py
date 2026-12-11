"""CodeJudge 启动脚本"""
import os
import sys

import uvicorn

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

# 保证输出使用 UTF-8，避免在 GBK 控制台下打印特殊字符时报错
for _stream in (sys.stdout, sys.stderr):
    try:
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from app.config import AI_API_KEY  # noqa: E402


def _p(msg: str) -> None:
    """安全打印，编码异常时降级输出"""
    try:
        print(msg)
    except UnicodeEncodeError:
        print(msg.encode("utf-8", errors="replace").decode("utf-8", errors="replace"))


if __name__ == "__main__":
    _p("=" * 62)
    _p("  CodeJudge · 编程刷题平台")
    _p("=" * 62)
    _p("  用户端：   http://127.0.0.1:8000/")
    _p("  后台管理： http://127.0.0.1:8000/admin")
    _p("  API 文档： http://127.0.0.1:8000/docs")
    _p("")
    _p("  演示账号：")
    _p("    管理员  admin / admin123")
    _p("    用户    coder01 / 123456")
    _p("")

    # 环境变量检查
    if not AI_API_KEY:
        _p("  [警告] 未检测到 MOONSHOT_API_KEY，AI 功能不可用")
        _p("    设置方式：")
        _p('      [Environment]::SetEnvironmentVariable(')
        _p('          "MOONSHOT_API_KEY", "sk-你的key", "User")')
        _p("")
    else:
        _p("  [正常] MOONSHOT_API_KEY 已从环境变量读取")
        _p("")

    _p("  按 Ctrl+C 停止服务")
    _p("=" * 62)
    _p("")

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=False, access_log=False)
