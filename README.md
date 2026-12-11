# CodeJudge · 在线判题平台

支持 Python / C / C++ / Java 多语言在线判题，集成 AI 讲解、AI Debug 与代码点评的刷题系统。

后端 FastAPI + MySQL，前端原生 JS + CodeMirror 6（无构建步骤），一套服务同时提供用户端与后台管理端。

## 功能特性

**刷题与判题**

- 题库浏览、标签筛选、关键词搜索、难度分级、通过率统计
- 在线编辑器（CodeMirror 6）支持四种语言，可切换、可重置、可保存草稿
- 提交后真实编译运行，逐用例比对输出，返回通过/答案错误/超时/运行错误/编译错误
- 判题历史、提交详情、代码回看、排行榜
- 题解社区：发布题解、点赞、评论

**AI 能力（基于 Kimi / Moonshot）**

- AI 讲解：给出思路分析而非直接答案
- AI Debug：针对报错信息定位问题并给出修改建议
- AI 代码点评：从正确性、复杂度、可读性三方面评价已通过代码
- AI 批量导入题目：上传 DOCX 自动解析成结构化题目

**用户与运营**

- 注册登录（JWT）、个人中心、做题记录
- 后台管理：题目增删改查、测试用例管理、用户管理、提交数据统计
- 数据库初始脚本内置演示题库与演示账号

## 技术栈

| 层次 | 技术 |
|---|---|
| 后端框架 | FastAPI 0.162、Uvicorn |
| 数据库 | MySQL 5.7 / 8.0，aiomysql + SQLAlchemy（async）、PyMySQL |
| 认证 | JWT（python-jose），密码哈希存储，请求头 Bearer Token |
| 判题 | `subprocess` 调用 gcc / g++ / javac / python3，临时目录隔离 |
| AI | OpenAI SDK 兼容接口，模型服务可换（默认 Moonshot `kimi-k2.6`） |
| 前端 | 原生 HTML/CSS/JS + CodeMirror 6，由后端 `StaticFiles` 直接托管 |
| 文档 | 自动生成 Swagger（`/docs`）、ReDoc（`/redoc`） |
| 包管理 | uv（`pyproject.toml` + `uv.lock`） |

## 目录结构

```
codejudge/
└── 04_源代码/
    ├── backend/           后端服务
    │   ├── app/
    │   │   ├── main.py    应用入口、路由注册、静态资源挂载
    │   │   ├── config.py  配置（数据库、JWT、判题限制、AI）
    │   │   ├── judge.py   多语言编译运行与安全校验
    │   │   ├── auth.py    JWT 签发与校验
    │   │   ├── routers/   user_auth / problem / solution / ai / admin / ai_import
    │   │   └── models/    数据模型
    │   ├── init.sql       建库建表 + 演示数据
    │   ├── run.py         启动脚本
    │   ├── README.md      后端详细说明
    │   └── .env.example   环境变量模板
    ├── frontend/
    │   ├── user-web/      用户端（登录、题库、答题、排行）
    │   └── admin-web/     管理端（题库、用例、用户、统计）
    └── README.txt         项目说明（含课程信息）
```

## 快速开始

**环境要求**

| 依赖 | 版本 |
|---|---|
| Python | 3.12+ |
| MySQL | 5.7+ |
| GCC / G++ | 14+（C/C++ 判题） |
| JDK | 21+（Java 判题） |

**1. 启动数据库**

```powershell
docker start mysql57
```

**2. 初始化数据库**（脚本会重建表，勿在已有数据上执行）

```powershell
cd 04_源代码\backend
Get-Content init.sql | docker exec -i mysql57 mysql -uroot -p123456 --default-character-set=utf8mb4
```

**3. 配置环境变量**

复制 `.env.example` 为 `.env`，按需修改：

```ini
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=123456
DB_NAME=codejudge
SECRET_KEY=换成你自己的随机串
AI_BASE_URL=https://api.moonshot.cn/v1
AI_MODEL=kimi-k2.6
```

`SECRET_KEY` 用于签发 JWT，代码里有默认值，部署到任何公开环境前务必改掉。

AI 相关功能的密钥通过环境变量 `MOONSHOT_API_KEY` 注入，**不要写进仓库**；不配置也能正常判题，仅 AI 功能不可用。

**4. 安装依赖并启动**

```powershell
cd 04_源代码\backend
uv sync
uv run run.py
```

| 地址 | 说明 |
|---|---|
| http://127.0.0.1:8000/ | 用户端 |
| http://127.0.0.1:8000/admin | 后台管理 |
| http://127.0.0.1:8000/docs | Swagger 接口文档 |

**演示账号**

| 角色 | 账号 | 密码 |
|---|---|---|
| 管理员 | `admin` | `admin123` |
| 普通用户 | `coder01` | `123456` |

仅供本地演示，请勿用于线上。

## 判题是怎么做的

1. 前端 `POST` 代码、语言、题目 ID 到 `/api/solutions/submit`
2. 后端先做安全检查：按语言匹配禁用模式（如 Python 的 `subprocess`、`os.system`、`socket`，C 系的 `system`、`fork`、`exec`），命中直接拒绝
3. 在系统临时目录下为本次提交建独立工作目录，写入源文件
4. 编译（如果在编译型语言中）：`gcc -O2 -std=c11` / `g++ -std=c++17` / `javac -encoding UTF-8`，编译失败直接返回编译错误信息
5. 逐个测试用例运行，把用例输入写入子进程 stdin，捕获 stdout/stderr，按 `JUDGE_TIMEOUT_MS` 超时强杀，输出超过 `JUDGE_MAX_OUTPUT` 截断
6. 去除行尾空白后与期望输出比对，全部通过为 Accepted，否则记录第一个失败用例
7. 结果写入 `submission` 表，返回耗时、内存与逐用例结果

> 判题依赖宿主机编译器，未做容器级隔离，仅适合本地/教学使用，不要直接暴露到公网。

## 说明

- 前端无构建流程，改完 `user-web` / `admin-web` 里的文件刷新页面即可生效（后端以静态目录挂载）
- 数据库连接、判题超时与输出上限、AI 模型都在 `app/config.py` 集中配置
- 完整启动细节见 `04_源代码/backend/README.md`