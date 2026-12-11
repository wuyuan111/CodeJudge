"""后台管理路由"""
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

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_admin
from ..db import (
    AiLog, Problem, Solution, SolutionComment, SolutionLike,
    Submission, TestCase, User, get_session,
)
from ..schemas import ApiResponse

router = APIRouter(prefix="/api/admin", tags=["后台管理"])


# ============================================================
# 数据看板
# ============================================================
@router.get("/dashboard", summary="数据看板", response_model=ApiResponse)
async def dashboard(_: dict = Depends(get_current_admin),
                    session: AsyncSession = Depends(get_session)):
    user_count = (await session.execute(select(func.count(User.id)))).scalar() or 0
    problem_count = (await session.execute(select(func.count(Problem.id)))).scalar() or 0
    submission_count = (await session.execute(select(func.count(Submission.id)))).scalar() or 0
    ac_count = (await session.execute(
        select(func.count(Submission.id)).where(Submission.status == "AC"))).scalar() or 0
    solution_count = (await session.execute(select(func.count(Solution.id)))).scalar() or 0
    ai_count = (await session.execute(select(func.count(AiLog.id)))).scalar() or 0

    # 难度分布
    diff_result = await session.execute(
        select(Problem.difficulty, func.count(Problem.id)).group_by(Problem.difficulty)
    )
    diff_stats = [{"name": r[0], "count": r[1]} for r in diff_result.all()]

    # 判题结果分布
    status_result = await session.execute(
        select(Submission.status, func.count(Submission.id)).group_by(Submission.status)
    )
    status_stats = [{"name": r[0], "count": r[1]} for r in status_result.all()]

    # 近 7 天提交趋势
    trend = []
    today = datetime.now().date()
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        start = datetime.combine(day, datetime.min.time())
        end = start + timedelta(days=1)
        cnt = (await session.execute(
            select(func.count(Submission.id))
            .where(Submission.create_time >= start, Submission.create_time < end)
        )).scalar() or 0
        trend.append({"date": day.strftime("%m-%d"), "count": cnt})

    # 通过率与题目列表保持一致：分母排除 CE（编译错误不算有效尝试）
    valid_count = (await session.execute(
        select(func.count(Submission.id)).where(Submission.status != "CE"))).scalar() or 0
    ac_rate = round(ac_count / valid_count * 100, 1) if valid_count else 0.0

    return ApiResponse(code=200, message="获取成功", data={
        "userCount": user_count,
        "problemCount": problem_count,
        "submissionCount": submission_count,
        "acCount": ac_count,
        "validCount": valid_count,
        "acRate": ac_rate,
        "solutionCount": solution_count,
        "aiCount": ai_count,
        "diffStats": diff_stats,
        "statusStats": status_stats,
        "submitTrend": trend,
    })


# ============================================================
# 题目管理
# ============================================================
class ProblemRequest(BaseModel):
    title: str
    language: str = "python"
    difficulty: str = "简单"
    content: str
    inputFormat: str = ""
    outputFormat: str = ""
    sampleInput: str = ""
    sampleOutput: str = ""
    hint: str = ""
    timeLimit: int = 3000
    memoryLimit: int = 256
    tags: str = ""
    codeTemplate: str = ""
    status: int = 1


@router.get("/problems", summary="题目列表", response_model=ApiResponse)
async def admin_problems(page: int = 1, size: int = 10, keyword: str = "",
                         _: dict = Depends(get_current_admin),
                         session: AsyncSession = Depends(get_session)):
    stmt = select(Problem)
    cnt = select(func.count(Problem.id))
    if keyword:
        cond = Problem.title.like(f"%{keyword}%")
        stmt = stmt.where(cond)
        cnt = cnt.where(cond)

    total = (await session.execute(cnt)).scalar() or 0
    result = await session.execute(
        # 按 ID 倒序：新建的题目排在最前面，方便管理员刚加完就能看到
        stmt.order_by(Problem.id.desc()).offset((page - 1) * size).limit(size)
    )
    problems = result.scalars().all()

    items = []
    for p in problems:
        d = p.to_dict(with_content=False)
        tc_count = (await session.execute(
            select(func.count(TestCase.id)).where(TestCase.problem_id == p.id)
        )).scalar() or 0
        d["testcaseCount"] = tc_count
        items.append(d)

    return ApiResponse(code=200, message="获取成功", data={
        "total": total, "page": page, "size": size, "list": items,
    })


@router.post("/problems", summary="新增题目", response_model=ApiResponse)
async def create_problem(req: ProblemRequest,
                         _: dict = Depends(get_current_admin),
                         session: AsyncSession = Depends(get_session)):
    p = Problem(
        title=req.title.strip(),
        language=req.language,
        difficulty=req.difficulty,
        content=req.content,
        input_format=req.inputFormat,
        output_format=req.outputFormat,
        sample_input=req.sampleInput,
        sample_output=req.sampleOutput,
        hint=req.hint,
        time_limit=req.timeLimit,
        memory_limit=req.memoryLimit,
        tags=req.tags,
        code_template=req.codeTemplate,
        status=req.status,
    )
    session.add(p)
    await session.commit()
    await session.refresh(p)
    return ApiResponse(code=200, message="新增成功", data=p.to_dict())


@router.put("/problems/{pid}", summary="修改题目", response_model=ApiResponse)
async def update_problem(pid: int, req: ProblemRequest,
                         _: dict = Depends(get_current_admin),
                         session: AsyncSession = Depends(get_session)):
    p = await session.get(Problem, pid)
    if not p:
        return ApiResponse(code=404, message="题目不存在")

    p.title = req.title.strip()
    p.language = req.language
    p.difficulty = req.difficulty
    p.content = req.content
    p.input_format = req.inputFormat
    p.output_format = req.outputFormat
    p.sample_input = req.sampleInput
    p.sample_output = req.sampleOutput
    p.hint = req.hint
    p.time_limit = req.timeLimit
    p.memory_limit = req.memoryLimit
    p.tags = req.tags
    p.code_template = req.codeTemplate
    p.status = req.status

    await session.commit()
    return ApiResponse(code=200, message="修改成功", data=p.to_dict())


@router.delete("/problems/{pid}", summary="删除题目", response_model=ApiResponse)
async def delete_problem(pid: int,
                         _: dict = Depends(get_current_admin),
                         session: AsyncSession = Depends(get_session)):
    p = await session.get(Problem, pid)
    if not p:
        return ApiResponse(code=404, message="题目不存在")

    await session.execute(delete(TestCase).where(TestCase.problem_id == pid))
    await session.execute(delete(Submission).where(Submission.problem_id == pid))
    await session.execute(delete(SolutionLike).where(
        SolutionLike.solution_id.in_(select(Solution.id).where(Solution.problem_id == pid))))
    await session.execute(delete(SolutionComment).where(
        SolutionComment.solution_id.in_(select(Solution.id).where(Solution.problem_id == pid))))
    await session.execute(delete(Solution).where(Solution.problem_id == pid))
    await session.delete(p)
    await session.commit()
    return ApiResponse(code=200, message="删除成功")


# ============================================================
# 测试用例管理
# ============================================================
class TestCaseRequest(BaseModel):
    inputData: str
    expected: str
    isSample: int = 0
    sortOrder: int = 0


@router.get("/problems/{pid}/testcases", summary="测试用例列表", response_model=ApiResponse)
async def list_testcases(pid: int,
                         _: dict = Depends(get_current_admin),
                         session: AsyncSession = Depends(get_session)):
    result = await session.execute(
        select(TestCase).where(TestCase.problem_id == pid)
        .order_by(TestCase.is_sample.desc(), TestCase.sort_order)
    )
    cases = result.scalars().all()
    return ApiResponse(code=200, message="获取成功", data=[tc.to_dict() for tc in cases])


@router.post("/problems/{pid}/testcases", summary="新增测试用例", response_model=ApiResponse)
async def create_testcase(pid: int, req: TestCaseRequest,
                          _: dict = Depends(get_current_admin),
                          session: AsyncSession = Depends(get_session)):
    tc = TestCase(
        problem_id=pid,
        input_data=req.inputData,
        expected=req.expected,
        is_sample=req.isSample,
        sort_order=req.sortOrder,
    )
    session.add(tc)
    await session.commit()
    await session.refresh(tc)
    return ApiResponse(code=200, message="新增成功", data=tc.to_dict())


@router.delete("/testcases/{tc_id}", summary="删除测试用例", response_model=ApiResponse)
async def delete_testcase(tc_id: int,
                         _: dict = Depends(get_current_admin),
                         session: AsyncSession = Depends(get_session)):
    tc = await session.get(TestCase, tc_id)
    if not tc:
        return ApiResponse(code=404, message="测试用例不存在")
    await session.delete(tc)
    await session.commit()
    return ApiResponse(code=200, message="删除成功")


# ============================================================
# 提交记录
# ============================================================
@router.get("/submissions", summary="提交记录", response_model=ApiResponse)
async def admin_submissions(page: int = 1, size: int = 15, status: str = "",
                            _: dict = Depends(get_current_admin),
                            session: AsyncSession = Depends(get_session)):
    stmt = select(Submission)
    cnt = select(func.count(Submission.id))
    if status:
        stmt = stmt.where(Submission.status == status)
        cnt = cnt.where(Submission.status == status)

    total = (await session.execute(cnt)).scalar() or 0
    result = await session.execute(
        stmt.order_by(Submission.id.desc()).offset((page - 1) * size).limit(size)
    )
    subs = result.scalars().all()

    items = []
    for s in subs:
        d = s.to_dict(with_code=False)
        user = await session.get(User, s.user_id)
        d["userName"] = user.nickname if user else "未知"
        p = await session.get(Problem, s.problem_id)
        d["problemTitle"] = p.title if p else "已删除"
        items.append(d)

    return ApiResponse(code=200, message="获取成功", data={
        "total": total, "page": page, "size": size, "list": items,
    })


# ============================================================
# 用户管理
# ============================================================
@router.get("/users", summary="用户列表", response_model=ApiResponse)
async def admin_users(page: int = 1, size: int = 10, keyword: str = "",
                      _: dict = Depends(get_current_admin),
                      session: AsyncSession = Depends(get_session)):
    stmt = select(User)
    cnt = select(func.count(User.id))
    if keyword:
        cond = or_(User.username.like(f"%{keyword}%"), User.nickname.like(f"%{keyword}%"))
        stmt = stmt.where(cond)
        cnt = cnt.where(cond)

    total = (await session.execute(cnt)).scalar() or 0
    result = await session.execute(
        stmt.order_by(User.solved_count.desc()).offset((page - 1) * size).limit(size)
    )
    users = result.scalars().all()

    return ApiResponse(code=200, message="获取成功", data={
        "total": total, "page": page, "size": size,
        "list": [u.to_dict() for u in users],
    })


class StatusRequest(BaseModel):
    status: int


@router.put("/users/{uid}/status", summary="启用/禁用用户", response_model=ApiResponse)
async def toggle_user(uid: int, req: StatusRequest,
                      _: dict = Depends(get_current_admin),
                      session: AsyncSession = Depends(get_session)):
    user = await session.get(User, uid)
    if not user:
        return ApiResponse(code=404, message="用户不存在")
    if user.role == "admin":
        return ApiResponse(code=400, message="不能禁用管理员")
    user.status = req.status
    await session.commit()
    return ApiResponse(code=200, message="操作成功")


# ============================================================
# AI 调用记录
# ============================================================
@router.get("/ai-logs", summary="AI调用记录", response_model=ApiResponse)
async def ai_logs(page: int = 1, size: int = 15,
                  _: dict = Depends(get_current_admin),
                  session: AsyncSession = Depends(get_session)):
    total = (await session.execute(select(func.count(AiLog.id)))).scalar() or 0
    result = await session.execute(
        select(AiLog).order_by(AiLog.id.desc()).offset((page - 1) * size).limit(size)
    )
    logs = result.scalars().all()

    items = []
    for lg in logs:
        user = await session.get(User, lg.user_id)
        p = await session.get(Problem, lg.problem_id) if lg.problem_id else None
        items.append({
            "id": lg.id,
            "userName": user.nickname if user else "未知",
            "problemTitle": p.title if p else "-",
            "action": lg.action,
            "inputText": (lg.input_text or "")[:100],
            "outputText": (lg.output_text or "")[:150],
            "createTime": lg.create_time.strftime("%Y-%m-%d %H:%M:%S") if lg.create_time else "",
        })

    return ApiResponse(code=200, message="获取成功", data={
        "total": total, "page": page, "size": size, "list": items,
    })

