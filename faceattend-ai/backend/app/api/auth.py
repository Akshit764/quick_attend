from __future__ import annotations

from datetime import datetime, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.core.limiter import limiter
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.session import get_db
from app.models.models import Role, Student, Teacher, User
from app.schemas.schemas import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserSummary,
)
from app.services.audit import write_audit_log


router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()


def _build_user_summary(user: User) -> UserSummary:
    return UserSummary(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.name if user.role else "STUDENT",
        is_active=user.is_active,
        teacher_id=user.teacher_profile.id if user.teacher_profile else None,
        student_id=user.student_profile.id if user.student_profile else None,
        last_login_at=user.last_login_at,
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit(settings.RATE_LIMIT_LOGIN)
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .options(
            joinedload(User.role),
            joinedload(User.teacher_profile),
            joinedload(User.student_profile),
        )
        .filter(User.email == payload.email.lower())
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        write_audit_log(
            db,
            action="LOGIN_FAILED",
            resource_type="auth",
            resource_id=payload.email.lower(),
            ip_address=request.client.host if request.client else None,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled",
        )

    user.last_login_at = datetime.now(timezone.utc)
    role_name = user.role.name if user.role else "STUDENT"
    access_token = create_access_token(user.id, user.email, role_name)
    refresh_token = create_refresh_token(user.id, user.email, role_name)

    write_audit_log(
        db,
        actor=user,
        action="LOGIN_SUCCESS",
        resource_type="user",
        resource_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(user)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=_build_user_summary(user),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(request: Request, payload: RegisterRequest, db: Session = Depends(get_db)):
    # Public self-registration only permits STUDENT role to prevent privilege escalation
    if payload.role != "STUDENT":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Self-registration is restricted to STUDENT accounts. Contact an Administrator for ADMIN or TEACHER accounts.",
        )

    email_norm = payload.email.lower()
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    role = db.query(Role).filter(Role.name == "STUDENT").first()
    if not role:
        raise HTTPException(status_code=500, detail="System roles are not initialized")

    roll_num = (payload.roll_number or f"STU{int(datetime.now(timezone.utc).timestamp())}").strip()
    if db.query(Student).filter(Student.roll_number == roll_num).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Roll number already exists")

    user = User(
        email=email_norm,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role_id=role.id,
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()

    student = Student(
        user_id=user.id,
        roll_number=roll_num,
        full_name=payload.full_name.strip(),
        email=email_norm,
        phone=payload.phone,
        department_id=payload.department_id,
        course_id=payload.course_id,
        semester=payload.semester,
        section=payload.section,
    )
    db.add(student)
    db.flush()

    write_audit_log(
        db,
        actor=user,
        action="USER_REGISTER",
        resource_type="student",
        resource_id=student.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(user)

    access_token = create_access_token(user.id, user.email, "STUDENT")
    refresh_token = create_refresh_token(user.id, user.email, "STUDENT")
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=_build_user_summary(user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)):
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
        user_id = int(decoded["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    user = (
        db.query(User)
        .options(
            joinedload(User.role),
            joinedload(User.teacher_profile),
            joinedload(User.student_profile),
        )
        .filter(User.id == user_id)
        .first()
    )
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not active")

    role_name = user.role.name if user.role else "STUDENT"
    new_access = create_access_token(user.id, user.email, role_name)
    new_refresh = create_refresh_token(user.id, user.email, role_name)
    return TokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        user=_build_user_summary(user),
    )


@router.get("/me", response_model=UserSummary)
def get_me(current_user: User = Depends(get_current_user)):
    return _build_user_summary(current_user)
