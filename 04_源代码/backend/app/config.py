"""配置

配置来源优先级（从高到低）：
    1. 系统环境变量（推荐方式，如 MOONSHOT_API_KEY）
    2. 项目根目录的 .env 文件
    3. 代码内置默认值

注意：load_dotenv(override=False) 表示已存在的环境变量不会被 .env 覆盖，
      因此可以把敏感信息（如 API Key）配置在系统环境变量中，避免写入代码仓库。
"""
import os

from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# override=False：系统环境变量优先于 .env 文件
load_dotenv(os.path.join(BASE_DIR, ".env"), override=False)


def _get(key: str, default: str = "") -> str:
    """读取配置项，兼容去掉首尾空格的情况"""
    return os.environ.get(key, default).strip()


# ---------- 数据库配置 ----------
DB_USER = _get("DB_USER", "root")
DB_PASSWORD = _get("DB_PASSWORD", "123456")
DB_HOST = _get("DB_HOST", "127.0.0.1")
DB_PORT = _get("DB_PORT", "3306")
DB_NAME = _get("DB_NAME", "codejudge")

DATABASE_URL = f"mysql+aiomysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# ---------- AI 服务配置 ----------
# API Key 优先从系统环境变量 MOONSHOT_API_KEY 读取
AI_API_KEY = _get("MOONSHOT_API_KEY")
AI_BASE_URL = _get("AI_BASE_URL", "https://api.moonshot.cn/v1")
AI_MODEL = _get("AI_MODEL", "kimi-k2.6")

# ---------- JWT 配置 ----------
SECRET_KEY = _get("SECRET_KEY", "codejudge-secret-2026")
ALGORITHM = "HS256"
TOKEN_EXPIRE_MINUTES = 60 * 24 * 7

# ---------- 判题配置 ----------
JUDGE_TIMEOUT_MS = 3000        # 默认超时（毫秒）
JUDGE_MEMORY_MB = 256          # 内存限制（MB）
JUDGE_MAX_OUTPUT = 10000       # 输出长度上限

HOST = "0.0.0.0"
PORT = 8000


def check_env() -> bool:
    """检查关键配置是否就绪，返回是否全部正常"""
    ok = True

    if not AI_API_KEY:
        print("  [警告] 未配置 MOONSHOT_API_KEY，AI 相关功能将不可用")
        print("         设置方式（PowerShell，永久生效）：")
        print("           [Environment]::SetEnvironmentVariable(")
        print('             "MOONSHOT_API_KEY", "sk-你的key", "User")')
        print("         或在 backend/.env 中配置")
        ok = False

    return ok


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
