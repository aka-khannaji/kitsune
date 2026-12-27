"""Signup, login, me."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..models import User
from ..schemas import AuthOut, LoginIn, RegisterIn, UserOut
from ..security import current_user, hash_password, issue_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

ACCENTS = ["#ff3d5a", "#ff8a3d", "#4ad9c4", "#8b7dff", "#ffd166", "#ff6fb5"]


@router.post("/register", response_model=AuthOut, status_code=201)
async def register(payload: RegisterIn, session: AsyncSession = Depends(get_session)):
    user = User(
        email=payload.email.lower(),
        username=payload.username,
        display_name=payload.display_name.strip(),
        password_hash=hash_password(payload.password),
        accent=ACCENTS[abs(hash(payload.username)) % len(ACCENTS)],
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "That email or username is already taken") from None
    return AuthOut(token=issue_token(str(user.id)), user=UserOut.model_validate(user))


@router.post("/login", response_model=AuthOut)
async def login(payload: LoginIn, session: AsyncSession = Depends(get_session)):
    ident = payload.email.lower()
    user = (
        await session.execute(select(User).where(or_(User.email == ident, User.username == ident)))
    ).scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    return AuthOut(token=issue_token(str(user.id)), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(current_user)):
    return UserOut.model_validate(user)
