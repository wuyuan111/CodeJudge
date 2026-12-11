================================================================================
  CodeJudge · 编程刷题平台    项目启动说明与环境配置
================================================================================

  项目名称 ：CodeJudge 编程刷题平台
  课程名称 ：Python-AI 应用实战
  版本    ：v1.0.0


--------------------------------------------------------------------------------
一、项目简介
--------------------------------------------------------------------------------

  CodeJudge 是一个支持多语言在线判题、集成 AI 智能辅助、拥有完整题解社区的
  编程刷题平台。

  核心能力：
    · 支持 Python / C / C++ / Java 四种语言的在线判题
    · 基于 CodeMirror 6 的 Web 代码编辑器（语法高亮、自动补全、括号匹配）
    · AI 题目讲解、Debug 助手、代码点评三项智能辅助，支持对话上下文记忆
    · AI 智能导入：上传题目截图自动提取题面并生成测试用例
    · 题解社区（发布、点赞、评论）
    · 排行榜与个人中心
    · 后台管理：数据看板、题目与测试用例管理、用户管理、AI 调用审计


--------------------------------------------------------------------------------
二、目录结构
--------------------------------------------------------------------------------

  04_源代码/
    ├── backend/                 后端代码（FastAPI）
    │   ├── app/
    │   │   ├── main.py          应用入口、路由注册、静态资源挂载
    │   │   ├── config.py        配置（数据库 / AI / JWT）
    │   │   ├── db.py            数据库连接与 ORM 模型定义
    │   │   ├── auth.py          JWT 鉴权（用户 / 管理员）
    │   │   ├── judge.py         多语言判题引擎
    │   │   ├── ai_service.py    AI 服务（讲解 / 调试 / 点评）
    │   │   ├── ai_import.py     AI 智能导入（图片 / 文字解析）
    │   │   ├── schemas.py       通用响应模型
    │   │   └── routers/         业务路由
    │   │       ├── user_auth.py     用户注册与登录
    │   │       ├── problem.py       题库浏览与判题
    │   │       ├── solution.py      题解社区
    │   │       ├── ai.py            AI 功能接口
    │   │       ├── ai_import.py     AI 智能导入接口
    │   │       └── admin.py         后台管理接口
    │   ├── init.sql            数据库初始化脚本（完整版见 02_数据库文档）
    │   ├── run.py               启动脚本
    │   ├── pyproject.toml       依赖声明（uv 管理）
    │   └── tests/               接口自动化测试脚本
    │       ├── test_common.py       测试公共模块（服务检查与请求封装）
    │       ├── test_api.py          基础接口测试
    │       ├── test_multilang.py    多语言判题测试
    │       ├── test_admin_add.py    管理员增题测试
    │       ├── test_ai_import.py    AI 智能导入测试
    │       ├── test_ai_memory.py    AI 对话记忆测试
    │       └── rehearse.py          演示流程彩排
    │
    └── frontend/                前端代码（原生 HTML + CSS + JS）
        ├── user-web/            用户端页面
        │   ├── index.html           首页
        │   ├── problems.html        题库列表
        │   ├── problem.html         题目详情与判题（核心页面）
        │   ├── solutions.html       题解列表
        │   ├── solution.html        题解详情
        │   ├── submissions.html     提交记录
        │   ├── leaderboard.html     排行榜
        │   ├── profile.html         个人中心
        │   ├── login.html           用户端登录
        │   ├── register.html        用户注册
        │   ├── css/style.css        统一样式
        │   ├── js/                  页面脚本
        │   └── lib/codemirror/      CodeMirror 6 本地打包文件
        └── admin-web/           后台管理端页面
            ├── index.html           数据看板
            ├── problems.html        题目管理（含 AI 智能导入）
            ├── submissions.html     提交记录管理
            ├── users.html           用户管理
            ├── ai-logs.html         AI 调用记录
            ├── login.html           后台登录
            ├── css/admin.css        后台样式
            └── js/admin.js          后台公共脚本


--------------------------------------------------------------------------------
三、环境要求
--------------------------------------------------------------------------------

  软件              版本要求        说明
  ----------------  --------------  ----------------------------------------
  Python            3.12 及以上     后端运行环境
  MySQL             5.7 及以上      数据库（建议使用 Docker 容器）
  uv                最新版          Python 依赖管理工具
  GCC               14 及以上       编译 C / C++ 题目
  JDK               21 及以上       编译 Java 题目
  浏览器            Chrome / Edge   需支持 ES6+ 与 ES Module


--------------------------------------------------------------------------------
四、环境准备
--------------------------------------------------------------------------------

  步骤 1：启动 MySQL 数据库（Docker 方式）

      docker start mysql57

      若容器不存在，先创建：
          docker run -d --name mysql57 -p 3306:3306 ^
              -e MYSQL_ROOT_PASSWORD=123456 mysql:5.7

  步骤 2：初始化数据库

       进入 04_源代码/backend 目录执行：
          Get-Content init.sql | docker exec -i mysql57 mysql ^
              -uroot -p123456 --default-character-set=utf8mb4

      也可以直接使用 02_数据库文档 中的《数据库初始化脚本.sql》：
          docker exec -i mysql57 mysql -uroot -p123456 ^
              --default-character-set=utf8mb4 < 数据库初始化脚本.sql

      ★ 必须指定 --default-character-set=utf8mb4，否则中文与 Emoji 会写入失败。

  步骤 3：配置环境变量

      配置优先级：系统环境变量 > .env 文件 > 代码内置默认值

      3.1 配置 AI 服务的 API Key（推荐写入系统环境变量，不落盘到文件）

          在 PowerShell 中执行（永久写入用户环境变量）：
              [Environment]::SetEnvironmentVariable(
                  "MOONSHOT_API_KEY", "sk-你的Kimi_API_Key", "User")

          执行后需重新打开终端或重启 IDE 才能生效。
          验证是否生效：
              [Environment]::GetEnvironmentVariable("MOONSHOT_API_KEY", "User")

          临时使用（仅当前窗口有效）也可直接设置：
              $env:MOONSHOT_API_KEY = "sk-你的key"

      3.2 配置数据库连接

          复制 backend/.env.example 为 backend/.env，修改以下内容：

              DB_USER=root
              DB_PASSWORD=123456        ← 你的 MySQL 密码
              DB_HOST=127.0.0.1
              DB_PORT=3306
              DB_NAME=codejudge
              AI_BASE_URL=https://api.moonshot.cn/v1
              AI_MODEL=kimi-k2.6

  步骤 4：安装依赖

       cd 04_源代码/backend
      uv sync

      若 uv 未安装：
          pip install uv


--------------------------------------------------------------------------------
五、启动项目
--------------------------------------------------------------------------------

   cd 04_源代码/backend
  uv run run.py

  启动成功后终端输出：

      ==============================================================
        CodeJudge · 编程刷题平台
      ==============================================================
        用户端：   http://127.0.0.1:8000/
        后台管理： http://127.0.0.1:8000/admin
        API 文档： http://127.0.0.1:8000/docs

        演示账号：
          管理员  admin / admin123
          用户    coder01 / 123456

        按 Ctrl+C 停止服务
      ==============================================================


--------------------------------------------------------------------------------
六、访问地址与演示账号
--------------------------------------------------------------------------------

  用户端首页    ：http://127.0.0.1:8000/
  后台管理端    ：http://127.0.0.1:8000/admin
  接口文档      ：http://127.0.0.1:8000/docs

  ┌────────────┬────────────┬──────────────────────────────┐
  │  角色       │  账号       │  密码                        │
  ├────────────┼────────────┼──────────────────────────────┤
  │  管理员     │  admin     │  admin123                    │
  │  普通用户   │  coder01   │  123456                      │
  │  普通用户   │  coder02   │  123456                      │
  │  普通用户   │  coder03   │  123456                      │
  └────────────┴────────────┴──────────────────────────────┘

  说明：用户端登录页左下角提供「管理员登录」入口，可直接跳转到后台登录页。
        两个端的登录态相互独立，管理员不会出现在用户端排行榜中。


--------------------------------------------------------------------------------
七、常见问题
--------------------------------------------------------------------------------

  Q1：启动报 [Errno 10048] 地址已在使用
  A1：8000 端口被其他进程占用，关闭占用进程即可：
          Get-NetTCPConnection -LocalPort 8000 -State Listen |
              ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
      或改用其他端口启动：
          uv run uvicorn app.main:app --host 127.0.0.1 --port 8001

  Q2：报 ImportError: The SQLAlchemy asyncio module requires greenlet
  A2：缺少 greenlet 依赖，执行 uv sync 重新安装。

  Q3：数据库连接报错 Can't connect to MySQL server
  A3：确认 MySQL 容器已启动：docker ps 查看；并检查 .env 中的账号密码配置。

  Q4：插入中文报 Incorrect string value
  A4：导入 SQL 时未指定字符集，命令中加上 --default-character-set=utf8mb4。

  Q5：启动时提示「未检测到 MOONSHOT_API_KEY」
  A5：环境变量未生效。执行 [Environment]::SetEnvironmentVariable(
          "MOONSHOT_API_KEY", "sk-你的key", "User") 后重新打开终端或重启 IDE。

  Q6：AI 功能返回 429 错误
  A6：AI 服务商有调用频率限制，稍等 1-2 分钟后重试即可。

  Q7：C / C++ / Java 题目判题报编译错误
  A7：检查环境是否安装对应编译器：
          gcc --version
          g++ --version
          javac -version
      未安装则无法编译对应语言的题目。

  Q8：前端页面样式错乱
  A8：浏览器缓存问题，按 Ctrl+F5 强制刷新。


--------------------------------------------------------------------------------
八、接口自动化测试
--------------------------------------------------------------------------------

  测试脚本统一放在 backend/tests/ 目录下，启动服务后可执行：

       cd 04_源代码/backend

      uv run python tests/test_api.py          # 基础接口测试（39 项）
      uv run python tests/test_multilang.py    # 多语言判题测试（13 项）
      uv run python tests/test_admin_add.py    # 管理员增题测试（17 项）
      uv run python tests/test_ai_import.py    # AI 智能导入测试
      uv run python tests/test_ai_memory.py    # AI 对话记忆测试
      uv run python tests/rehearse.py          # 演示流程彩排脚本

  也可使用 PyCharm 右上角的运行配置：
      启动 CodeJudge / 接口测试 / 演示彩排

  说明：
    1. 测试脚本依赖后端服务，请先启动服务再执行测试；
       若服务未启动，脚本会给出明确提示而非报错。
    2. AI 相关测试会调用外部 AI 服务，请勿连续高频执行，以免触发 429 限流。
    3. tests/test_common.py 为测试公共模块，包含服务检查与请求封装。


--------------------------------------------------------------------------------
九、技术栈清单
--------------------------------------------------------------------------------

  后端：
    FastAPI          Web 框架，自动生成 OpenAPI 文档
    Uvicorn          ASGI 服务器
    SQLAlchemy 2.x   ORM（异步模式）
    aiomysql         MySQL 异步驱动
    PyMySQL          MySQL 同步驱动（备用）
    python-jose      JWT 令牌编解码
    cryptography     密码学支持
    OpenAI SDK       调用 Kimi（Moonshot）大模型接口
    python-dotenv    环境变量加载
    python-multipart 文件上传支持
    python-docx      文档生成（本实训项目文档）
    uv               依赖管理与虚拟环境

  前端：
    HTML5 / CSS3 / JavaScript ES6+   原生实现，不使用任何前端框架
    CodeMirror 6                    代码编辑器（本地打包，零外网依赖）
    Markdown                        题面与题解渲染（自实现解析器）

  数据库：
    MySQL 5.7，字符集 utf8mb4，存储引擎 InnoDB


================================================================================
                                        文档结束
================================================================================
