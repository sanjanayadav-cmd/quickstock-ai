"""JWT Authentication routes including one-click Demo Manager login."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import User, UserRole, get_db, increment_usage_counter, seed_default_users
from app.security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


class UserProfile(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    default_store_id: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: UserProfile


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=4, max_length=128)


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=6, max_length=128)
    default_store_id: str = Field(default="STR01", min_length=3, max_length=20)


def _to_profile(user: User) -> UserProfile:
    return UserProfile(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        default_store_id=user.default_store_id,
    )


def _issue_token_response(user: User) -> TokenResponse:
    token, expires_in = create_access_token(
        subject=user.email,
        role=user.role,
        full_name=user.full_name,
        default_store_id=user.default_store_id,
    )
    return TokenResponse(
        access_token=token,
        expires_in_seconds=expires_in,
        user=_to_profile(user),
    )


@router.post("/demo", response_model=TokenResponse, summary="One-click Continue as Demo Manager")
def demo_login(db: Session = Depends(get_db)) -> TokenResponse:
    """Issue a DEMO role JWT with zero signup required — pre-loaded with synthetic store data."""
    seed_default_users(db)
    user = db.scalar(select(User).where(User.email == "demo@quickstock.ai"))
    if user is None:
        raise HTTPException(status_code=500, detail="Demo account could not be initialized.")
    increment_usage_counter(db, "demo_logins")
    return _issue_token_response(user)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=422, detail="Please enter a valid email address.")
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=UserRole.MANAGER.value,  # Self-signup always receives MANAGER (never ADMIN)
        default_store_id=payload.default_store_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _issue_token_response(user)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    return _issue_token_response(user)


@router.get("/me", response_model=UserProfile)
def get_me(user: User = Depends(get_current_user)) -> UserProfile:
    return _to_profile(user)
