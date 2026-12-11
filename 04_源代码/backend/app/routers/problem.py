"""题库与判题路由"""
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

import asyncio
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, get_optional_user
from ..db import Problem, Submission, TestCase, User, get_session
from ..judge import judge as run_judge
from ..schemas import ApiResponse

router = APIRouter(prefix="/api", tags=["题库与判题"])


async def _problem_stats(session: AsyncSession, problem_ids: list) -> dict:
    """实时统计各题的提交数、通过数与通过率

    通过率只统计「有效提交」（排除 CE 编译错误），
    因为代码写错导致编译不通过，不应该拉低题目的真实难度评估。
    """
    if not problem_ids:
        return {}

    result = await session.execute(
        select(
            Submission.problem_id,
            func.count(Submission.id),
            func.sum(case((Submission.status == "AC", 1), else_=0)),
            func.sum(case((Submission.status != "CE", 1), else_=0)),
        )
        .where(Submission.problem_id.in_(problem_ids))
        .group_by(Submission.problem_id)
    )

    stats = {}
    for pid, total, ac, valid in result.all():
        # MySQL 的 SUM() 返回 DECIMAL，SQLAlchemy 会转成字符串，这里统一转 int
        total = int(total or 0)
        ac = int(ac or 0)
        valid = int(valid or 0)
        # 分母用有效提交数（排除 CE 编译错误）：
        # 代码写错导致编译不通过，不应该拉低题目的真实难度评估
        rate = round(ac / valid * 100, 1) if valid else 0.0
        stats[pid] = {"total": total, "ac": ac, "valid": valid, "rate": rate}

    return stats


# ============================================================
# 题目列表
# ============================================================
@router.get("/problems", summary="题目列表", response_model=ApiResponse)
async def list_problems(
    page: int = 1, size: int = 20,
    difficulty: str = "", keyword: str = "", tag: str = "", language: str = "",
    current: dict = Depends(get_optional_user),
    session: AsyncSession = Depends(get_session),
):
    page = max(1, page)
    size = min(max(size, 1), 50)

    stmt = select(Problem).where(Problem.status == 1)
    cnt = select(func.count(Problem.id)).where(Problem.status == 1)

    if difficulty:
        stmt = stmt.where(Problem.difficulty == difficulty)
        cnt = cnt.where(Problem.difficulty == difficulty)
    if keyword:
        kw = f"%{keyword}%"
        cond = or_(Problem.title.like(kw), Problem.content.like(kw))
        stmt = stmt.where(cond)
        cnt = cnt.where(cond)
    if tag:
        stmt = stmt.where(Problem.tags.like(f"%{tag}%"))
        cnt = cnt.where(Problem.tags.like(f"%{tag}%"))
    if language:
        stmt = stmt.where(Problem.language == language)
        cnt = cnt.where(Problem.language == language)

    total = (await session.execute(cnt)).scalar() or 0
    result = await session.execute(
        stmt.order_by(Problem.id).offset((page - 1) * size).limit(size)
    )
    problems = result.scalars().all()

    # 当前用户已通过的题
    solved_ids = set()
    if current:
        sr = await session.execute(
            select(Submission.problem_id)
            .where(Submission.user_id == current["id"], Submission.status == "AC")
            .distinct()
        )
        solved_ids = set(sr.scalars().all())

    # 通过率实时统计（不用累加字段，避免数据失真）
    stats = await _problem_stats(session, [p.id for p in problems])

    items = []
    for p in problems:
        d = p.to_dict(with_content=False)
        d["solved"] = p.id in solved_ids
        st = stats.get(p.id, {"total": 0, "ac": 0, "rate": 0.0})
        d["submitCount"] = st["total"]
        d["acceptCount"] = st["ac"]
        d["acceptRate"] = st["rate"]
        items.append(d)

    return ApiResponse(code=200, message="获取成功", data={
        "total": total, "page": page, "size": size, "list": items,
    })


@router.get("/languages", summary="支持的编程语言", response_model=ApiResponse)
async def list_languages():
    """返回可用的编程语言列表"""
    from ..judge import language_list
    return ApiResponse(code=200, message="获取成功", data=language_list())


@router.get("/categories", summary="分类列表（兼容接口）", response_model=ApiResponse)
async def list_categories(session: AsyncSession = Depends(get_session)):
    """按难度维度返回题目分类，供前端筛选使用"""
    result = await session.execute(
        select(Problem.difficulty, func.count(Problem.id))
        .where(Problem.status == 1)
        .group_by(Problem.difficulty)
    )
    order = {"简单": 1, "中等": 2, "困难": 3}
    rows = sorted(
        [{"id": i, "name": r[0], "count": r[1]} for i, r in enumerate(result.all(), 1)],
        key=lambda x: order.get(x["name"], 9),
    )
    return ApiResponse(code=200, message="获取成功", data=rows)


# ============================================================
# 题目详情
# ============================================================
@router.get("/problems/{problem_id}", summary="题目详情", response_model=ApiResponse)
async def get_problem(problem_id: int,
                      current: dict = Depends(get_optional_user),
                      session: AsyncSession = Depends(get_session)):
    problem = await session.get(Problem, problem_id)
    if not problem or problem.status != 1:
        return ApiResponse(code=404, message="题目不存在")

    d = problem.to_dict()

    # 只返回样例测试用例
    tc_result = await session.execute(
        select(TestCase)
        .where(TestCase.problem_id == problem_id, TestCase.is_sample == 1)
        .order_by(TestCase.sort_order)
    )
    d["sampleCases"] = [tc.to_dict() for tc in tc_result.scalars().all()]

    # 通过率实时统计
    stats = await _problem_stats(session, [problem_id])
    st = stats.get(problem_id, {"total": 0, "ac": 0, "valid": 0, "rate": 0.0})
    d["submitCount"] = st["total"]
    d["acceptCount"] = st["ac"]
    d["acceptRate"] = st["rate"]

    # 当前用户状态
    d["solved"] = False
    if current:
        sr = await session.execute(
            select(Submission.id).where(
                Submission.user_id == current["id"],
                Submission.problem_id == problem_id,
                Submission.status == "AC",
            ).limit(1)
        )
        d["solved"] = sr.scalars().first() is not None

    return ApiResponse(code=200, message="获取成功", data=d)


# ============================================================
# 运行（仅样例测试）
# ============================================================
class RunRequest(BaseModel):
    code: str
    problem_id: int
    language: str = "python"


@router.post("/run", summary="运行代码（样例测试）", response_model=ApiResponse)
async def run_sample(req: RunRequest,
                     current: dict = Depends(get_current_user),
                     session: AsyncSession = Depends(get_session)):
    problem = await session.get(Problem, req.problem_id)
    if not problem:
        return ApiResponse(code=404, message="题目不存在")

    # 语言以题目设定为准，允许用户临时切换
    language = req.language or problem.language

    tc_result = await session.execute(
        select(TestCase)
        .where(TestCase.problem_id == req.problem_id, TestCase.is_sample == 1)
        .order_by(TestCase.sort_order)
    )
    cases = tc_result.scalars().all()

    if not cases:
        return ApiResponse(code=400, message="该题目没有样例测试用例")

    testcases = [
        {"input": tc.input_data, "expected": tc.expected, "isSample": 1}
        for tc in cases
    ]

    result = await asyncio.to_thread(run_judge, req.code, testcases, language, problem.time_limit)
    return ApiResponse(code=200, message="运行完成", data=result)


# ============================================================
# 提交判题
# ============================================================
class SubmitRequest(BaseModel):
    code: str
    problem_id: int
    language: str = "python"


@router.post("/submit", summary="提交判题", response_model=ApiResponse)
async def submit(req: SubmitRequest,
                 current: dict = Depends(get_current_user),
                 session: AsyncSession = Depends(get_session)):
    problem = await session.get(Problem, req.problem_id)
    if not problem:
        return ApiResponse(code=404, message="题目不存在")

    if not req.code.strip():
        return ApiResponse(code=400, message="代码不能为空")

    language = req.language or problem.language

    # 取所有测试用例
    tc_result = await session.execute(
        select(TestCase)
        .where(TestCase.problem_id == req.problem_id)
        .order_by(TestCase.is_sample.desc(), TestCase.sort_order)
    )
    cases = tc_result.scalars().all()

    if not cases:
        return ApiResponse(code=400, message="该题目没有测试用例")

    testcases = [
        {"input": tc.input_data, "expected": tc.expected, "isSample": tc.is_sample}
        for tc in cases
    ]

    # 在独立线程中执行判题（避免阻塞事件循环）
    result = await asyncio.to_thread(run_judge, req.code, testcases, language, problem.time_limit)

    # 保存提交记录
    submission = Submission(
        user_id=current["id"],
        problem_id=req.problem_id,
        code=req.code,
        language=language,
        status=result["status"],
        error_msg=(result.get("errorMsg") or "")[:1000],
        pass_count=result["passCount"],
        total_count=result["totalCount"],
        runtime=result["runtime"],
    )
    session.add(submission)

    # 统计字段不再累加（避免与实时统计不一致导致数据失真）
    user = await session.get(User, current["id"])
    if user:
        user.submit_count += 1

    await session.commit()
    await session.refresh(submission)

    # 首次 AC 时更新已解决数
    if result["status"] == "AC" and user:
        ac_count = (await session.execute(
            select(func.count(func.distinct(Submission.problem_id)))
            .where(Submission.user_id == current["id"], Submission.status == "AC")
        )).scalar() or 0
        user.solved_count = ac_count
        await session.commit()

    return ApiResponse(code=200, message="判题完成", data={
        **result,
        "submissionId": submission.id,
    })


# ============================================================
# 提交记录
# ============================================================
@router.get("/submissions", summary="我的提交记录", response_model=ApiResponse)
async def my_submissions(page: int = 1, size: int = 15, problem_id: int = 0,
                         current: dict = Depends(get_current_user),
                         session: AsyncSession = Depends(get_session)):
    stmt = select(Submission).where(Submission.user_id == current["id"])
    cnt = select(func.count(Submission.id)).where(Submission.user_id == current["id"])

    if problem_id:
        stmt = stmt.where(Submission.problem_id == problem_id)
        cnt = cnt.where(Submission.problem_id == problem_id)

    total = (await session.execute(cnt)).scalar() or 0
    result = await session.execute(
        stmt.order_by(Submission.id.desc()).offset((page - 1) * size).limit(size)
    )
    subs = result.scalars().all()

    items = []
    for s in subs:
        d = s.to_dict(with_code=False)
        p = await session.get(Problem, s.problem_id)
        d["problemTitle"] = p.title if p else "已删除"
        d["difficulty"] = p.difficulty if p else "-"
        items.append(d)

    return ApiResponse(code=200, message="获取成功", data={
        "total": total, "page": page, "size": size, "list": items,
    })


@router.get("/submissions/{sub_id}", summary="提交详情", response_model=ApiResponse)
async def submission_detail(sub_id: int,
                            current: dict = Depends(get_current_user),
                            session: AsyncSession = Depends(get_session)):
    sub = await session.get(Submission, sub_id)
    if not sub:
        return ApiResponse(code=404, message="提交记录不存在")
    if sub.user_id != current["id"] and current["role"] != "admin":
        return ApiResponse(code=403, message="无权查看")

    d = sub.to_dict()
    p = await session.get(Problem, sub.problem_id)
    d["problemTitle"] = p.title if p else "已删除"
    return ApiResponse(code=200, message="获取成功", data=d)


# ============================================================
# 排行榜
# ============================================================
@router.get("/leaderboard", summary="排行榜", response_model=ApiResponse)
async def leaderboard(limit: int = 20, session: AsyncSession = Depends(get_session)):
    """排行榜：只统计普通用户，管理员不参与答题排名

    数据从 submission 表实时聚合，不依赖 user 表的冗余统计字段。
    """
    # 实时聚合每个用户的提交数与 AC 题数（排除编译错误 CE 的无效尝试）
    agg = await session.execute(
        select(
            Submission.user_id,
            func.count(Submission.id).label("total"),
            func.sum(case((Submission.status == "AC", 1), else_=0)).label("ac"),
        )
        .where(Submission.status != "CE")
        .group_by(Submission.user_id)
    )
    agg_map = {int(uid): {"total": int(t or 0), "ac": int(a or 0)}
               for uid, t, a in agg.all()}

    # 已通过题目数（去重）
    solved = await session.execute(
        select(Submission.user_id,
               func.count(func.distinct(Submission.problem_id)))
        .where(Submission.status == "AC")
        .group_by(Submission.user_id)
    )
    solved_map = {int(uid): int(c or 0) for uid, c in solved.all()}

    result = await session.execute(
        select(User).where(User.status == 1, User.role == "user")
    )
    users = result.scalars().all()

    # 排序：AC 题数降序，同分按提交数升序
    def sort_key(u):
        s = solved_map.get(u.id, 0)
        c = agg_map.get(u.id, {}).get("total", 0)
        return (-s, c, u.id)

    users = sorted(users, key=sort_key)[:limit]

    items = []
    for i, u in enumerate(users, 1):
        d = u.to_dict()
        # 用实时值覆盖冗余字段
        d["solvedCount"] = solved_map.get(u.id, 0)
        d["submitCount"] = agg_map.get(u.id, {}).get("total", 0)
        d["rank"] = i
        items.append(d)

    return ApiResponse(code=200, message="获取成功", data=items)


# ============================================================
# 标签
# ============================================================
@router.get("/tags", summary="标签列表", response_model=ApiResponse)
async def list_tags(session: AsyncSession = Depends(get_session)):
    from ..db import Tag
    result = await session.execute(select(Tag).order_by(Tag.id))
    tags = result.scalars().all()
    return ApiResponse(code=200, message="获取成功", data=[
        {"id": t.id, "name": t.name, "color": t.color} for t in tags
    ])

