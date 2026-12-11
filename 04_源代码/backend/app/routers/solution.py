"""题解路由（博客式）"""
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

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, get_optional_user
from ..db import Problem, Solution, SolutionComment, SolutionLike, User, get_session
from ..schemas import ApiResponse

router = APIRouter(prefix="/api", tags=["题解"])


# ============================================================
# 题解列表
# ============================================================
@router.get("/problems/{problem_id}/solutions", summary="题解列表", response_model=ApiResponse)
async def list_solutions(problem_id: int,
                         current: dict = Depends(get_optional_user),
                         session: AsyncSession = Depends(get_session)):
    result = await session.execute(
        select(Solution)
        .where(Solution.problem_id == problem_id, Solution.status == 1)
        .order_by(Solution.like_count.desc(), Solution.id.desc())
    )
    solutions = result.scalars().all()

    liked_ids = set()
    if current:
        lr = await session.execute(
            select(SolutionLike.solution_id).where(SolutionLike.user_id == current["id"])
        )
        liked_ids = set(lr.scalars().all())

    items = []
    for s in solutions:
        d = s.to_dict(with_content=False)
        author = await session.get(User, s.user_id)
        if author:
            d["author"] = {"id": author.id, "nickname": author.nickname, "avatar": author.avatar}
        d["liked"] = s.id in liked_ids
        items.append(d)

    return ApiResponse(code=200, message="获取成功", data=items)


# ============================================================
# 题解详情
# ============================================================
@router.get("/solutions/{solution_id}", summary="题解详情", response_model=ApiResponse)
async def get_solution(solution_id: int,
                       current: dict = Depends(get_optional_user),
                       session: AsyncSession = Depends(get_session)):
    sol = await session.get(Solution, solution_id)
    if not sol or sol.status != 1:
        return ApiResponse(code=404, message="题解不存在")

    # 浏览量 +1
    await session.execute(
        update(Solution).where(Solution.id == solution_id)
        .values(view_count=Solution.view_count + 1)
    )
    await session.commit()
    await session.refresh(sol)

    d = sol.to_dict()

    author = await session.get(User, sol.user_id)
    if author:
        d["author"] = {"id": author.id, "nickname": author.nickname,
                       "avatar": author.avatar, "bio": author.bio}

    problem = await session.get(Problem, sol.problem_id)
    if problem:
        d["problem"] = {"id": problem.id, "title": problem.title,
                        "difficulty": problem.difficulty}

    liked = False
    if current:
        lr = await session.execute(
            select(SolutionLike).where(
                SolutionLike.solution_id == solution_id,
                SolutionLike.user_id == current["id"],
            )
        )
        liked = lr.scalars().first() is not None
    d["liked"] = liked

    return ApiResponse(code=200, message="获取成功", data=d)


# ============================================================
# 创建 / 更新 / 删除题解
# ============================================================
class SolutionRequest(BaseModel):
    problem_id: int
    title: str
    content: str
    code: str = ""
    language: str = "python"


@router.post("/solutions", summary="发布题解", response_model=ApiResponse)
async def create_solution(req: SolutionRequest,
                          current: dict = Depends(get_current_user),
                          session: AsyncSession = Depends(get_session)):
    if not req.title.strip():
        return ApiResponse(code=400, message="标题不能为空")
    if not req.content.strip():
        return ApiResponse(code=400, message="正文不能为空")

    problem = await session.get(Problem, req.problem_id)
    if not problem:
        return ApiResponse(code=404, message="题目不存在")

    sol = Solution(
        problem_id=req.problem_id,
        user_id=current["id"],
        title=req.title.strip(),
        content=req.content,
        code=req.code,
        language=req.language,
    )
    session.add(sol)
    await session.commit()
    await session.refresh(sol)

    return ApiResponse(code=200, message="发布成功", data=sol.to_dict())


@router.delete("/solutions/{solution_id}", summary="删除题解", response_model=ApiResponse)
async def delete_solution(solution_id: int,
                          current: dict = Depends(get_current_user),
                          session: AsyncSession = Depends(get_session)):
    sol = await session.get(Solution, solution_id)
    if not sol:
        return ApiResponse(code=404, message="题解不存在")
    if sol.user_id != current["id"] and current["role"] != "admin":
        return ApiResponse(code=403, message="无权删除")

    await session.execute(delete(SolutionLike).where(SolutionLike.solution_id == solution_id))
    await session.execute(delete(SolutionComment).where(SolutionComment.solution_id == solution_id))
    await session.delete(sol)
    await session.commit()
    return ApiResponse(code=200, message="删除成功")


# ============================================================
# 点赞
# ============================================================
@router.post("/solutions/{solution_id}/like", summary="题解点赞", response_model=ApiResponse)
async def toggle_like(solution_id: int,
                      current: dict = Depends(get_current_user),
                      session: AsyncSession = Depends(get_session)):
    sol = await session.get(Solution, solution_id)
    if not sol:
        return ApiResponse(code=404, message="题解不存在")

    exist = await session.execute(
        select(SolutionLike).where(
            SolutionLike.solution_id == solution_id,
            SolutionLike.user_id == current["id"],
        )
    )
    like = exist.scalars().first()

    if like:
        await session.delete(like)
        sol.like_count = max(0, sol.like_count - 1)
        liked = False
    else:
        session.add(SolutionLike(solution_id=solution_id, user_id=current["id"]))
        sol.like_count += 1
        liked = True

    await session.commit()
    return ApiResponse(code=200, message="操作成功",
                       data={"liked": liked, "likeCount": sol.like_count})


# ============================================================
# 评论
# ============================================================
class CommentRequest(BaseModel):
    content: str


@router.get("/solutions/{solution_id}/comments", summary="题解评论列表", response_model=ApiResponse)
async def list_comments(solution_id: int, session: AsyncSession = Depends(get_session)):
    result = await session.execute(
        select(SolutionComment)
        .where(SolutionComment.solution_id == solution_id)
        .order_by(SolutionComment.id.asc())
    )
    comments = result.scalars().all()

    items = []
    for c in comments:
        d = c.to_dict()
        author = await session.get(User, c.user_id)
        if author:
            d["author"] = {"id": author.id, "nickname": author.nickname, "avatar": author.avatar}
        items.append(d)

    return ApiResponse(code=200, message="获取成功", data=items)


@router.post("/solutions/{solution_id}/comments", summary="发表题解评论", response_model=ApiResponse)
async def create_comment(solution_id: int, req: CommentRequest,
                         current: dict = Depends(get_current_user),
                         session: AsyncSession = Depends(get_session)):
    if not req.content.strip():
        return ApiResponse(code=400, message="评论内容不能为空")

    sol = await session.get(Solution, solution_id)
    if not sol:
        return ApiResponse(code=404, message="题解不存在")

    c = SolutionComment(
        solution_id=solution_id,
        user_id=current["id"],
        content=req.content.strip()[:1000],
    )
    session.add(c)
    await session.commit()
    await session.refresh(c)

    d = c.to_dict()
    user = await session.get(User, current["id"])
    if user:
        d["author"] = {"id": user.id, "nickname": user.nickname, "avatar": user.avatar}

    return ApiResponse(code=200, message="评论成功", data=d)


@router.delete("/solution-comments/{comment_id}", summary="删除评论", response_model=ApiResponse)
async def delete_comment(comment_id: int,
                         current: dict = Depends(get_current_user),
                         session: AsyncSession = Depends(get_session)):
    c = await session.get(SolutionComment, comment_id)
    if not c:
        return ApiResponse(code=404, message="评论不存在")
    if c.user_id != current["id"] and current["role"] != "admin":
        return ApiResponse(code=403, message="无权删除")

    await session.delete(c)
    await session.commit()
    return ApiResponse(code=200, message="删除成功")


# ============================================================
# 全部题解（首页展示）
# ============================================================
@router.get("/solutions", summary="最新题解", response_model=ApiResponse)
async def latest_solutions(limit: int = 10, session: AsyncSession = Depends(get_session)):
    result = await session.execute(
        select(Solution).where(Solution.status == 1)
        .order_by(Solution.id.desc()).limit(limit)
    )
    solutions = result.scalars().all()

    items = []
    for s in solutions:
        d = s.to_dict(with_content=False)
        author = await session.get(User, s.user_id)
        if author:
            d["author"] = {"id": author.id, "nickname": author.nickname, "avatar": author.avatar}
        p = await session.get(Problem, s.problem_id)
        if p:
            d["problemTitle"] = p.title
        items.append(d)

    return ApiResponse(code=200, message="获取成功", data=items)

