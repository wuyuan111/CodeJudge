"""用户认证路由"""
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
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import create_token, get_current_user
from ..db import User, get_session
from ..schemas import ApiResponse

router = APIRouter(prefix="/api/auth", tags=["用户认证"])


class RegisterRequest(BaseModel):
    username: str
    password: str
    nickname: str = ""


class LoginRequest(BaseModel):
    username: str
    password: str
    scope: str = "user"   # user=用户端登录，admin=后台登录


@router.post("/register", summary="注册", response_model=ApiResponse)
async def register(req: RegisterRequest, session: AsyncSession = Depends(get_session)):
    if len(req.username) < 3:
        return ApiResponse(code=400, message="用户名至少 3 位")
    if len(req.password) < 6:
        return ApiResponse(code=400, message="密码至少 6 位")

    exist = await session.execute(select(User).where(User.username == req.username))
    if exist.scalars().first():
        return ApiResponse(code=400, message="用户名已存在")

    user = User(
        username=req.username,
        password=req.password,
        nickname=req.nickname or req.username,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)

    token = create_token(user.id, user.role)
    return ApiResponse(code=200, message="注册成功", data={"token": token, "user": user.to_dict()})


@router.post("/login", summary="登录", response_model=ApiResponse)
async def login(req: LoginRequest, session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(User).where(User.username == req.username))
    user = result.scalars().first()

    if not user or user.password != req.password:
        return ApiResponse(code=400, message="用户名或密码错误")
    if user.status != 1:
        return ApiResponse(code=403, message="账号已被禁用")

    # 按入口区分角色：用户端不开放管理员登录，后台只允许管理员
    if req.scope == "admin":
        if user.role != "admin":
            return ApiResponse(code=403, message="该账号不是管理员，无法登录控制台")
    else:
        if user.role == "admin":
            return ApiResponse(code=403, message="管理员请使用后台登录入口")

    token = create_token(user.id, user.role)
    return ApiResponse(code=200, message="登录成功", data={"token": token, "user": user.to_dict()})


@router.get("/me", summary="当前用户", response_model=ApiResponse)
async def me(current: dict = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    user = await session.get(User, current["id"])
    if not user:
        return ApiResponse(code=404, message="用户不存在")

    # 个人中心的统计从 submission 表实时聚合，不依赖冗余字段
    from sqlalchemy import case, func
    from ..db import Submission

    agg = await session.execute(
        select(
            func.count(Submission.id),
            func.sum(case((Submission.status == "AC", 1), else_=0)),
        )
        .where(Submission.user_id == user.id, Submission.status != "CE")
    )
    total, ac = agg.one()
    solved = await session.execute(
        select(func.count(func.distinct(Submission.problem_id)))
        .where(Submission.user_id == user.id, Submission.status == "AC")
    )
    data = user.to_dict()
    data["submitCount"] = int(total or 0)
    data["solvedCount"] = int(solved.scalar() or 0)
    return ApiResponse(code=200, message="获取成功", data=data)


class UpdateProfileRequest(BaseModel):
    nickname: str = None
    avatar: str = None
    bio: str = None


@router.put("/profile", summary="修改资料", response_model=ApiResponse)
async def update_profile(req: UpdateProfileRequest,
                         current: dict = Depends(get_current_user),
                         session: AsyncSession = Depends(get_session)):
    user = await session.get(User, current["id"])
    if not user:
        return ApiResponse(code=404, message="用户不存在")

    if req.nickname is not None:
        user.nickname = req.nickname
    if req.avatar is not None:
        user.avatar = req.avatar
    if req.bio is not None:
        user.bio = req.bio

    await session.commit()
    await session.refresh(user)
    return ApiResponse(code=200, message="修改成功", data=user.to_dict())

