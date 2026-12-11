# CodeJudge · 编程刷题平台

支持 Python / C / C++ / Java 多语言在线判题，集成 AI 讲解、Debug 与代码点评。

## 环境要求

| 依赖 | 版本 | 说明 |
|---|---|---|
| Python | 3.12+ | 后端运行环境 |
| MySQL | 5.7+ | 数据库（Docker 容器 `mysql57`） |
| GCC | 14+ | 编译 C / C++ 题目 |
| JDK | 21+ | 编译 Java 题目 |

## 快速开始

### 1. 启动数据库

```powershell
docker start mysql57
```

数据库连接信息在 `backend/.env` 中配置（默认 `root/123456@127.0.0.1:3306`）。

### 2. 初始化数据库

```powershell
cd backend
Get-Content init.sql | docker exec -i mysql57 mysql -uroot -p123456 --default-character-set=utf8mb4
```

### 3. 安装依赖

```powershell
cd backend
uv sync
```

### 4. 启动后端

```powershell
cd backend
uv run run.py
```

| 地址 | 说明 |
|---|---|
| http://127.0.0.1:8000/ | 用户端 |
| http://127.0.0.1:8000/admin | 后台管理 |
| http://127.0.0.1:8000/docs | Swagger 接口文档 |

### 演示账号

| 角色 | 账号 | 密码 |
|---|---|---|
| 管理员 | `admin` | `admin123` |
| 普通用户 | `coder01` | `123456` |

## 目录结构

```
codejudge/
├── backend/                 # FastAPI 后端（PyCharm 打开）
│   ├── app/
│   │   ├── main.py          # 应用入口、路由注册
│   │   ├── config.py        # 配置（数据库 / AI / JWT）
│   │   ├── db.py            # 数据库连接与 ORM 模型
│   │   ├── auth.py          # JWT 鉴权
│   │   ├── judge.py         # 多语言判题引擎
│   │   ├── ai_service.py    # AI 服务（讲解/调试/点评）
│   │   ├── schemas.py       # 通用响应模型
│   │   └── routers/         # 业务路由
│   ├── init.sql             # 数据库初始化脚本
│   ├── run.py               # 启动脚本
│   ├── test_api.py          # 接口测试
│   └── test_multilang.py    # 多语言判题测试
└── frontend/                # 原生 HTML/CSS/JS（VSCode 打开）
    ├── user-web/            # 用户端
    └── admin-web/           # 后台管理端
```

## 判题机制

用户代码在**受限子进程**中执行，与主服务隔离：

- 静态检查拦截危险操作（`import os`、`open()`、`system()` 等，各语言独立规则）
- 子进程超时强制终止（默认 3 秒）
- 编译产物置于临时目录，判完即删
- 环境变量清空至最小集，避免信息泄露
- 输出长度截断，防止撑爆内存

判定结果：`AC` 通过 / `WA` 答案错误 / `TLE` 超时 / `RE` 运行错误 / `CE` 编译错误

## AI 能力

| 功能 | 接口 | 说明 |
|---|---|---|
| 题目讲解 | `POST /api/ai/explain` | 讲思路，不直接给完整答案 |
| Debug 助手 | `POST /api/ai/debug` | 分析错误原因并指出问题 |
| 代码点评 | `POST /api/ai/review` | 复杂度分析与优化建议 |

AI 服务商为 Kimi（Moonshot），配置见 `backend/.env` 的 `MOONSHOT_API_KEY`。
