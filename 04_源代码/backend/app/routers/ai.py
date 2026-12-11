"""AI 功能路由：题目讲解 / debug / 代码点评"""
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
import logging

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..ai_service import debug as ai_debug
from ..ai_service import explain as ai_explain
from ..ai_service import review as ai_review
from ..auth import get_current_user
from ..db import AiLog, Problem, Submission, TestCase, get_session
from ..schemas import ApiResponse

router = APIRouter(prefix="/api/ai", tags=["AI功能"])
logger = logging.getLogger(__name__)


async def _save_log(session, user_id, problem_id, action, inp, out):
    try:
        session.add(AiLog(
            user_id=user_id, problem_id=problem_id, action=action,
            input_text=(inp or "")[:3000], output_text=(out or "")[:3000],
        ))
        await session.commit()
    except Exception as e:
        logger.warning("AI 日志写入失败: %s", e)


# ============================================================
# 1. 题目讲解
# ============================================================
class ExplainRequest(BaseModel):
    problem_id: int
    question: str = ""
    history: list = []          # 历史对话 [{"role": "user"/"assistant", "content": str}]


@router.post("/explain", summary="题目讲解", response_model=ApiResponse)
async def explain(req: ExplainRequest,
                  current: dict = Depends(get_current_user),
                  session: AsyncSession = Depends(get_session)):
    problem = await session.get(Problem, req.problem_id)
    if not problem:
        return ApiResponse(code=404, message="题目不存在")

    try:
        text = await asyncio.to_thread(
            ai_explain, problem.to_dict(), req.question, req.history
        )
    except Exception as e:
        logger.error("AI 讲解失败: %s", e)
        return ApiResponse(code=500, message=f"AI 调用失败：{e}")

    await _save_log(session, current["id"], req.problem_id, "explain", req.question, text)
    return ApiResponse(code=200, message="讲解完成", data={"answer": text})


# ============================================================
# 2. debug 助手
# ============================================================
class DebugRequest(BaseModel):
    submission_id: int = 0
    problem_id: int = 0
    code: str = ""


@router.post("/debug", summary="Debug 助手", response_model=ApiResponse)
async def debug(req: DebugRequest,
                current: dict = Depends(get_current_user),
                session: AsyncSession = Depends(get_session)):
    problem = None
    code = req.code
    judge_result = {}
    testcase = None

    if req.submission_id:
        sub = await session.get(Submission, req.submission_id)
        if sub:
            problem = await session.get(Problem, sub.problem_id)
            code = sub.code
            judge_result = {
                "status": sub.status,
                "errorMsg": sub.error_msg,
                "passCount": sub.pass_count,
                "totalCount": sub.total_count,
            }

            # 找第一个失败的测试用例
            tc_result = await session.execute(
                select(TestCase)
                .where(TestCase.problem_id == sub.problem_id)
                .order_by(TestCase.is_sample.desc(), TestCase.sort_order)
            )
            cases = tc_result.scalars().all()
            if sub.pass_count < len(cases):
                failed = cases[sub.pass_count]
                testcase = {
                    "input": failed.input_data,
                    "expected": failed.expected,
                }

    if problem is None and req.problem_id:
        problem = await session.get(Problem, req.problem_id)

    if problem is None:
        return ApiResponse(code=404, message="题目不存在")
    if not code.strip():
        return ApiResponse(code=400, message="没有可分析的代码")

    try:
        text = await asyncio.to_thread(ai_debug, problem.to_dict(), code, judge_result, testcase)
    except Exception as e:
        logger.error("AI debug 失败: %s", e)
        return ApiResponse(code=500, message=f"AI 调用失败：{e}")

    await _save_log(session, current["id"], problem.id, "debug", code[:500], text)
    return ApiResponse(code=200, message="分析完成", data={"answer": text})


# ============================================================
# 3. 代码点评
# ============================================================
class ReviewRequest(BaseModel):
    submission_id: int


@router.post("/review", summary="代码点评", response_model=ApiResponse)
async def review(req: ReviewRequest,
                 current: dict = Depends(get_current_user),
                 session: AsyncSession = Depends(get_session)):
    sub = await session.get(Submission, req.submission_id)
    if not sub:
        return ApiResponse(code=404, message="提交记录不存在")
    if sub.user_id != current["id"]:
        return ApiResponse(code=403, message="无权操作")

    if sub.status != "AC":
        return ApiResponse(code=400, message="只有通过的代码才能点评")

    # 已有点评直接返回
    if sub.ai_review:
        return ApiResponse(code=200, message="获取成功", data={"review": sub.ai_review})

    problem = await session.get(Problem, sub.problem_id)
    if not problem:
        return ApiResponse(code=404, message="题目不存在")

    try:
        text = await asyncio.to_thread(ai_review, problem.to_dict(), sub.code)
    except Exception as e:
        logger.error("AI 点评失败: %s", e)
        return ApiResponse(code=500, message=f"AI 调用失败：{e}")

    sub.ai_review = text
    await session.commit()

    await _save_log(session, current["id"], problem.id, "review", sub.code[:500], text)
    return ApiResponse(code=200, message="点评完成", data={"review": text})

