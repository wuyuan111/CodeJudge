"""数据库连接与 ORM 模型"""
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

from datetime import datetime

from sqlalchemy import BIGINT, DateTime, Integer, String, Text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from .config import DATABASE_URL

engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    pool_size=5,
    max_overflow=10,
    pool_recycle=3600,
    pool_pre_ping=True,
)

session_factory = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


# ---------- 用户 ----------
class User(Base):
    __tablename__ = "user"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    password: Mapped[str] = mapped_column(String(100), nullable=False)
    nickname: Mapped[str] = mapped_column(String(50), default="")
    avatar: Mapped[str] = mapped_column(String(20), default="😀")
    bio: Mapped[str] = mapped_column(String(200), default="")
    role: Mapped[str] = mapped_column(String(20), default="user")
    status: Mapped[int] = mapped_column(Integer, default=1)
    solved_count: Mapped[int] = mapped_column(Integer, default=0)
    submit_count: Mapped[int] = mapped_column(Integer, default=0)
    create_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "nickname": self.nickname or self.username,
            "avatar": self.avatar,
            "bio": self.bio,
            "role": self.role,
            "status": self.status,
            "solvedCount": self.solved_count,
            "submitCount": self.submit_count,
            "createTime": self.create_time.strftime("%Y-%m-%d %H:%M:%S") if self.create_time else "",
        }


# ---------- 标签 ----------
class Tag(Base):
    __tablename__ = "tag"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    color: Mapped[str] = mapped_column(String(20), default="#b45309")

    def to_dict(self):
        return {"id": self.id, "name": self.name, "color": self.color}


# ---------- 题目 ----------
class Problem(Base):
    __tablename__ = "problem"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    language: Mapped[str] = mapped_column(String(20), default="python")
    code_template: Mapped[str] = mapped_column(Text, nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(10), default="简单")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    input_format: Mapped[str] = mapped_column(String(500), default="")
    output_format: Mapped[str] = mapped_column(String(500), default="")
    sample_input: Mapped[str] = mapped_column(Text, nullable=True)
    sample_output: Mapped[str] = mapped_column(Text, nullable=True)
    hint: Mapped[str] = mapped_column(String(1000), default="")
    time_limit: Mapped[int] = mapped_column(Integer, default=3000)
    memory_limit: Mapped[int] = mapped_column(Integer, default=256)
    tags: Mapped[str] = mapped_column(String(200), default="")
    submit_count: Mapped[int] = mapped_column(Integer, default=0)
    accept_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[int] = mapped_column(Integer, default=1)
    create_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    def to_dict(self, with_content=True):
        d = {
            "id": self.id,
            "language": self.language,
            "codeTemplate": self.code_template or "",
            "title": self.title,
            "difficulty": self.difficulty,
            "inputFormat": self.input_format,
            "outputFormat": self.output_format,
            "sampleInput": self.sample_input or "",
            "sampleOutput": self.sample_output or "",
            "hint": self.hint,
            "timeLimit": self.time_limit,
            "memoryLimit": self.memory_limit,
            "tags": [t.strip() for t in self.tags.split(",") if t.strip()],
            "submitCount": self.submit_count,
            "acceptCount": self.accept_count,
            "acceptRate": round(self.accept_count / self.submit_count * 100, 1) if self.submit_count else 0,
            "status": self.status,
            "createTime": self.create_time.strftime("%Y-%m-%d %H:%M:%S") if self.create_time else "",
        }
        if with_content:
            d["content"] = self.content
        return d


# ---------- 测试用例 ----------
class TestCase(Base):
    __tablename__ = "testcase"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    problem_id: Mapped[int] = mapped_column(Integer, nullable=False)
    language: Mapped[str] = mapped_column(String(20), default="python")
    input_data: Mapped[str] = mapped_column(Text, nullable=False)
    expected: Mapped[str] = mapped_column(Text, nullable=False)
    is_sample: Mapped[int] = mapped_column(Integer, default=0)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    def to_dict(self):
        return {
            "id": self.id,
            "problemId": self.problem_id,
            "language": self.language,
            "inputData": self.input_data,
            "expected": self.expected,
            "isSample": self.is_sample,
            "sortOrder": self.sort_order,
        }


# ---------- 提交记录 ----------
class Submission(Base):
    __tablename__ = "submission"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    problem_id: Mapped[int] = mapped_column(Integer, nullable=False)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(20), default="python")
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    error_msg: Mapped[str] = mapped_column(String(1000), default="")
    pass_count: Mapped[int] = mapped_column(Integer, default=0)
    total_count: Mapped[int] = mapped_column(Integer, default=0)
    runtime: Mapped[int] = mapped_column(Integer, default=0)
    memory: Mapped[int] = mapped_column(Integer, default=0)
    ai_review: Mapped[str] = mapped_column(Text, nullable=True)
    create_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    def to_dict(self, with_code=True):
        d = {
            "id": self.id,
            "userId": self.user_id,
            "problemId": self.problem_id,
            "language": self.language,
            "status": self.status,
            "errorMsg": self.error_msg,
            "passCount": self.pass_count,
            "totalCount": self.total_count,
            "runtime": self.runtime,
            "memory": self.memory,
            "aiReview": self.ai_review,
            "createTime": self.create_time.strftime("%Y-%m-%d %H:%M:%S") if self.create_time else "",
        }
        if with_code:
            d["code"] = self.code
        return d


# ---------- 题解 ----------
class Solution(Base):
    __tablename__ = "solution"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    problem_id: Mapped[int] = mapped_column(Integer, nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    code: Mapped[str] = mapped_column(Text, nullable=True)
    language: Mapped[str] = mapped_column(String(20), default="python")
    view_count: Mapped[int] = mapped_column(Integer, default=0)
    like_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[int] = mapped_column(Integer, default=1)
    create_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    def to_dict(self, with_content=True):
        d = {
            "id": self.id,
            "problemId": self.problem_id,
            "userId": self.user_id,
            "title": self.title,
            "language": self.language,
            "viewCount": self.view_count,
            "likeCount": self.like_count,
            "status": self.status,
            "createTime": self.create_time.strftime("%Y-%m-%d %H:%M:%S") if self.create_time else "",
        }
        if with_content:
            d["content"] = self.content
            d["code"] = self.code or ""
        return d


# ---------- 题解点赞 ----------
class SolutionLike(Base):
    __tablename__ = "solution_like"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    solution_id: Mapped[int] = mapped_column(Integer, nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    create_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


# ---------- 题解评论 ----------
class SolutionComment(Base):
    __tablename__ = "solution_comment"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    solution_id: Mapped[int] = mapped_column(Integer, nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(String(1000), nullable=False)
    create_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    def to_dict(self):
        return {
            "id": self.id,
            "solutionId": self.solution_id,
            "userId": self.user_id,
            "content": self.content,
            "createTime": self.create_time.strftime("%Y-%m-%d %H:%M:%S") if self.create_time else "",
        }


# ---------- AI 日志 ----------
class AiLog(Base):
    __tablename__ = "ai_log"

    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    problem_id: Mapped[int] = mapped_column(Integer, default=0)
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    input_text: Mapped[str] = mapped_column(Text, nullable=True)
    output_text: Mapped[str] = mapped_column(Text, nullable=True)
    create_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


async def get_session() -> AsyncSession:
    async with session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

