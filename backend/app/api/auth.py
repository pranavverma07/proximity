"""
Auth API: registration and login endpoints.
"""

import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User

router = APIRouter(prefix="/auth", tags=["auth"])


# ── Request / Response Schemas ──


class RegisterRequest(BaseModel):
    display_name: str = Field(..., min_length=2, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    display_name: str
    friend_code: str


class MeResponse(BaseModel):
    user_id: str
    display_name: str
    email: str
    friend_code: str
    fcm_token: str | None


# ── Helper ──


def _generate_friend_code() -> str:
    """Generate a unique friend code in the format PROX-XXXXXXXX (8 uppercase hex chars)."""
    return f"PROX-{secrets.token_hex(4).upper()}"


# ── Endpoints ──


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
async def register(
    body: RegisterRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthResponse:
    # Check if email already exists
    existing = await db.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    # Generate a unique friend code (retry on collision)
    for _ in range(10):
        friend_code = _generate_friend_code()
        code_check = await db.execute(
            select(User).where(User.friend_code == friend_code)
        )
        if code_check.scalar_one_or_none() is None:
            break
    else:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate unique friend code. Please try again.",
        )

    user = User(
        display_name=body.display_name,
        email=body.email,
        password_hash=hash_password(body.password),
        friend_code=friend_code,
    )
    db.add(user)
    await db.flush()  # Populate user.id before creating token

    token = create_access_token(subject=str(user.id))

    return AuthResponse(
        access_token=token,
        user_id=str(user.id),
        display_name=user.display_name,
        friend_code=user.friend_code,
    )


@router.post(
    "/login",
    response_model=AuthResponse,
    summary="Login with email and password",
)
async def login(
    body: LoginRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthResponse:
    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()

    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token = create_access_token(subject=str(user.id))

    return AuthResponse(
        access_token=token,
        user_id=str(user.id),
        display_name=user.display_name,
        friend_code=user.friend_code,
    )


@router.get(
    "/me",
    response_model=MeResponse,
    summary="Get current user profile",
)
async def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> MeResponse:
    return MeResponse(
        user_id=str(current_user.id),
        display_name=current_user.display_name,
        email=current_user.email,
        friend_code=current_user.friend_code,
        fcm_token=current_user.fcm_token,
    )
