from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import security
from app.database import get_db
from app.models import User, UserSession
from app.schemas.auth import LoginRequest, LoginResponse, RegisterRequest
from app.schemas.user import UserResponse

router = APIRouter(tags=["权限验证"])


# 注册新用户
@router.post("/register", status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    user = User(
        username=payload.username,
        email=payload.email,
        password_hash=security.password_hasher.hash(payload.password),
        role="user",
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "用户名或邮箱已存在") from None
    return {
        "message": "注册成功",
        "user": {"uid": user.uid, "username": user.username, "email": user.email},
    }


# 兼容旧的登录地址
@router.post("/login", response_model=LoginResponse, include_in_schema=False)
# 验证用户名和密码，签发登录令牌
@router.post("/auth/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == payload.username))
    if not security.authenticate_password(payload.password, user):
        raise security.unauthorized("用户名或密码错误")
    return LoginResponse(
        message="登录成功",
        access_token=security.create_access_token(db, user),
        expires_in=security.ACCESS_TOKEN_SECONDS,
        user=UserResponse.model_validate(user),
    )


# 返回当前登录用户的信息
@router.get("/auth/me", response_model=UserResponse)
def current_user(user: User = Depends(security.get_current_user)):
    return user


# 退出登录并撤销当前会话
@router.post("/logout")
def logout(
    session: UserSession = Depends(security.get_session),
    db: Session = Depends(get_db),
):
    db.delete(session)
    db.commit()
    return {"message": "已退出登录"}


# 供管理员分页查询用户列表
@router.get("/users")
def list_users(
    q: str = Query(default="", max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    admin: User = Depends(security.require_admin),
):
    query = select(User)
    if q.strip():
        query = query.where(
            User.username.contains(q.strip(), autoescape=True)
            | User.email.contains(q.strip(), autoescape=True)
        )
    count = db.scalar(select(func.count()).select_from(query.subquery()))
    users = db.scalars(query.order_by(User.uid).offset((page - 1) * page_size).limit(page_size))
    return {"count": count, "items": [UserResponse.model_validate(user) for user in users]}


# 按用户名查询用户信息
@router.get("/users/{input_username}")
def get_user_by_username(
    input_username: str,
    db: Session = Depends(get_db),
    admin: User = Depends(security.require_admin),
):
    user = db.scalar(select(User).where(User.username == input_username))
    if user is None:
        raise HTTPException(404, "用户不存在")
    return {"uid": user.uid, "username": user.username, "email": user.email}
