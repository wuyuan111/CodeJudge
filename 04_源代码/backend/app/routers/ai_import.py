"""AI 智能导入路由：上传题目图片/文本，自动提取题目并生成题解"""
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

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from ..ai_import import import_from_image, import_from_text
from ..auth import get_current_admin
from ..db import AiLog, Problem, Solution, TestCase, get_session
from ..schemas import ApiResponse

router = APIRouter(prefix="/api/admin", tags=["AI智能导入"])
logger = logging.getLogger(__name__)


@router.post("/import/image", summary="上传题目图片，AI 自动提取题目与题解", response_model=ApiResponse)
async def import_by_image(
    file: UploadFile = File(...),
    _: dict = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    """上传题目截图，AI 识别后返回可直接填入表单的题目参数与题解内容"""
    content_type = (file.content_type or "image/png").lower()

    raw = await file.read()
    if not raw:
        return ApiResponse(code=400, message="图片内容为空")

    try:
        data = await asyncio.to_thread(import_from_image, raw, content_type)
    except ValueError as e:
        return ApiResponse(code=400, message=str(e))
    except Exception as e:
        logger.error("AI 图片导入失败: %s", e)
        return ApiResponse(code=500, message=f"AI 识别失败：{e}")

    await _save_log(session, _["id"], "import", f"图片导入: {file.filename}",
                    data.get("title", ""), data.get("solutionTitle", ""))

    return ApiResponse(code=200, message="识别成功", data=data)


@router.post("/import/text", summary="粘贴题目文字，AI 自动提取题目与题解", response_model=ApiResponse)
async def import_by_text(
    text: str = Form(...),
    _: dict = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    """粘贴题目文字描述，AI 提取后返回题目参数与题解内容"""
    try:
        data = await asyncio.to_thread(import_from_text, text)
    except ValueError as e:
        return ApiResponse(code=400, message=str(e))
    except Exception as e:
        logger.error("AI 文字导入失败: %s", e)
        return ApiResponse(code=500, message=f"AI 解析失败：{e}")

    await _save_log(session, _["id"], "import", text[:3000],
                    data.get("title", ""), data.get("solutionTitle", ""))

    return ApiResponse(code=200, message="解析成功", data=data)


@router.post("/import/apply", summary="保存 AI 导入的题目与题解", response_model=ApiResponse)
async def apply_import(
    payload: dict,
    _: dict = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    """将 AI 识别结果写入数据库：创建题目、测试用例与题解"""
    title = (payload.get("title") or "").strip()
    if not title:
        return ApiResponse(code=400, message="题目标题不能为空")

    # 1) 创建题目
    problem = Problem(
        language=payload.get("language") or "python",
        code_template=payload.get("codeTemplate") or "",
        title=title,
        difficulty=payload.get("difficulty") or "简单",
        content=payload.get("content") or "",
        input_format=payload.get("inputFormat") or "",
        output_format=payload.get("outputFormat") or "",
        sample_input=payload.get("sampleInput") or "",
        sample_output=payload.get("sampleOutput") or "",
        hint=payload.get("hint") or "",
        time_limit=int(payload.get("timeLimit") or 3000),
        memory_limit=int(payload.get("memoryLimit") or 256),
        tags=payload.get("tags") or "",
        status=1,
    )
    session.add(problem)
    await session.commit()
    await session.refresh(problem)

    # 2) 写入测试用例
    cases = payload.get("testcases") or []
    for tc in cases:
        session.add(TestCase(
            problem_id=problem.id,
            language=problem.language,
            input_data=tc.get("inputData", ""),
            expected=tc.get("expected", ""),
            is_sample=int(tc.get("isSample", 0)),
            sort_order=int(tc.get("sortOrder", 0)),
        ))
    await session.commit()

    # 3) 创建题解
    solution_id = 0
    sol_title = (payload.get("solutionTitle") or "").strip()
    sol_content = (payload.get("solutionContent") or "").strip()
    if sol_title and sol_content:
        sol = Solution(
            problem_id=problem.id,
            user_id=_["id"],
            title=sol_title,
            content=sol_content,
            code=payload.get("solutionCode") or "",
            language=payload.get("solutionLanguage") or problem.language,
        )
        session.add(sol)
        await session.commit()
        await session.refresh(sol)
        solution_id = sol.id

    return ApiResponse(code=200, message="导入成功", data={
        "problemId": problem.id,
        "solutionId": solution_id,
        "testcaseCount": len(cases),
        "title": problem.title,
    })


async def _save_log(session, user_id, action, inp, out, out2=""):
    """记录 AI 调用日志"""
    try:
        session.add(AiLog(
            user_id=user_id, problem_id=0, action=action,
            input_text=(inp or "")[:3000],
            output_text=f"{out} | {out2}"[:3000],
        ))
        await session.commit()
    except Exception:
        logger.warning("AI 导入日志写入失败")

