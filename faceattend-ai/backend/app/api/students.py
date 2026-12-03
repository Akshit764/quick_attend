from __future__ import annotations

import base64
import os
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.deps import get_current_user, require_roles
from app.core.firewall import safe_resolve_path, sanitize_filename, validate_and_decode_image_base64
from app.core.security import hash_password
from app.db.session import get_db
from app.models.models import (
    ClassRoom,
    Enrollment,
    FaceEmbedding,
    Role,
    Student,
    User,
)
from app.schemas.schemas import StudentCreate, StudentOut, StudentUpdate
from app.services.audit import write_audit_log


router = APIRouter(prefix="/students", tags=["Students"])
settings = get_settings()


def _save_profile_picture(base64_str: str, roll_number: str) -> str:
    try:
        data = validate_and_decode_image_base64(base64_str)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    profiles_dir = os.path.join(settings.UPLOAD_DIR, "profiles")
    os.makedirs(profiles_dir, exist_ok=True)
    safe_roll = sanitize_filename(roll_number, fallback="student")
    filename = f"{safe_roll}_{uuid.uuid4().hex[:8]}.jpg"
    filepath = safe_resolve_path(profiles_dir, filename)
    with open(filepath, "wb") as f:
        f.write(data)
    return f"/uploads/profiles/{filename}"


def _student_to_out(student: Student, db: Session) -> StudentOut:
    emb_count = (
        db.query(FaceEmbedding)
        .filter(FaceEmbedding.student_id == student.id, FaceEmbedding.is_active.is_(True))
        .count()
    )
    enrolled_ids = [
        e.class_id
        for e in (student.enrollments or [])
        if e.is_active
    ]
    return StudentOut(
        id=student.id,
        user_id=student.user_id,
        roll_number=student.roll_number,
        full_name=student.full_name,
        email=student.email,
        phone=student.phone,
        department_id=student.department_id,
        department_name=student.department.name if student.department else None,
        course_id=student.course_id,
        course_name=student.course.name if student.course else None,
        semester=student.semester,
        section=student.section,
        profile_picture_url=student.profile_picture_url,
        biometric_consent_given=student.biometric_consent_given,
        biometric_consent_at=student.biometric_consent_at,
        face_registered=student.face_registered,
        embedding_count=emb_count,
        enrolled_class_ids=enrolled_ids,
        is_active=student.user.is_active if student.user else True,
        created_at=student.created_at,
        updated_at=student.updated_at,
    )


@router.get("", response_model=list[StudentOut])
def list_students(
    search: Optional[str] = Query(default=None),
    department_id: Optional[int] = Query(default=None),
    course_id: Optional[int] = Query(default=None),
    semester: Optional[int] = Query(default=None),
    section: Optional[str] = Query(default=None),
    class_id: Optional[int] = Query(default=None),
    face_registered: Optional[bool] = Query(default=None),
    current_user: User = Depends(require_roles("ADMIN", "TEACHER")),
    db: Session = Depends(get_db),
):
    q = db.query(Student).options(
        joinedload(Student.user),
        joinedload(Student.department),
        joinedload(Student.course),
        joinedload(Student.enrollments),
    )
    if search:
        term = f"%{search.strip()}%"
        q = q.filter((Student.full_name.ilike(term)) | (Student.roll_number.ilike(term)) | (Student.email.ilike(term)))
    if department_id:
        q = q.filter(Student.department_id == department_id)
    if course_id:
        q = q.filter(Student.course_id == course_id)
    if semester:
        q = q.filter(Student.semester == semester)
    if section:
        q = q.filter(Student.section == section)
    if face_registered is not None:
        q = q.filter(Student.face_registered.is_(face_registered))
    if class_id:
        q = q.join(Student.enrollments).filter(
            Enrollment.class_id == class_id,
            Enrollment.is_active.is_(True),
        )

    students = q.order_by(Student.created_at.desc()).all()
    return [_student_to_out(s, db) for s in students]


@router.post("", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
def create_student(
    request: Request,
    payload: StudentCreate,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    email_norm = payload.email.lower().strip()
    roll_norm = payload.roll_number.strip()

    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(status_code=409, detail="A user with this email already exists")
    if db.query(Student).filter(Student.roll_number == roll_norm).first():
        raise HTTPException(status_code=409, detail="A student with this roll number already exists")

    student_role = db.query(Role).filter(Role.name == "STUDENT").first()
    if not student_role:
        raise HTTPException(status_code=500, detail="STUDENT role missing")

    user = User(
        email=email_norm,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role_id=student_role.id,
        is_active=True,
    )
    db.add(user)
    db.flush()

    pic_url = None
    if payload.profile_picture_base64:
        pic_url = _save_profile_picture(payload.profile_picture_base64, roll_norm)

    student = Student(
        user_id=user.id,
        roll_number=roll_norm,
        full_name=payload.full_name.strip(),
        email=email_norm,
        phone=payload.phone,
        department_id=payload.department_id,
        course_id=payload.course_id,
        semester=payload.semester,
        section=payload.section.strip(),
        profile_picture_url=pic_url,
        biometric_consent_given=payload.biometric_consent_given,
        biometric_consent_at=datetime.now(timezone.utc) if payload.biometric_consent_given else None,
        face_registered=False,
    )
    db.add(student)
    db.flush()

    for cid in set(payload.class_ids):
        cls = db.query(ClassRoom).filter(ClassRoom.id == cid).first()
        if cls:
            db.add(Enrollment(student_id=student.id, class_id=cid, is_active=True))

    write_audit_log(
        db,
        actor=current_user,
        action="STUDENT_CREATED",
        resource_type="student",
        resource_id=student.id,
        after_state={"roll_number": student.roll_number, "email": student.email},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(student)
    return _student_to_out(student, db)


@router.get("/{student_id}", response_model=StudentOut)
def get_student(
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role_name = current_user.role.name.upper()
    if role_name == "STUDENT":
        if not current_user.student_profile or current_user.student_profile.id != student_id:
            raise HTTPException(status_code=403, detail="Students can only view their own profile")

    student = (
        db.query(Student)
        .options(
            joinedload(Student.user),
            joinedload(Student.department),
            joinedload(Student.course),
            joinedload(Student.enrollments),
        )
        .filter(Student.id == student_id)
        .first()
    )
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    return _student_to_out(student, db)


@router.put("/{student_id}", response_model=StudentOut)
def update_student(
    student_id: int,
    request: Request,
    payload: StudentUpdate,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    student = (
        db.query(Student)
        .options(
            joinedload(Student.user),
            joinedload(Student.department),
            joinedload(Student.course),
            joinedload(Student.enrollments),
        )
        .filter(Student.id == student_id)
        .first()
    )
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    before = {"full_name": student.full_name, "roll_number": student.roll_number, "semester": student.semester}

    if payload.full_name is not None:
        student.full_name = payload.full_name.strip()
        if student.user:
            student.user.full_name = student.full_name
    if payload.roll_number is not None:
        roll_norm = payload.roll_number.strip()
        dup = db.query(Student).filter(Student.roll_number == roll_norm, Student.id != student_id).first()
        if dup:
            raise HTTPException(status_code=409, detail="Roll number already in use")
        student.roll_number = roll_norm
    if payload.email is not None:
        email_norm = payload.email.lower().strip()
        dup_u = db.query(User).filter(User.email == email_norm, User.id != student.user_id).first()
        if dup_u:
            raise HTTPException(status_code=409, detail="Email already in use")
        student.email = email_norm
        if student.user:
            student.user.email = email_norm
    if payload.phone is not None:
        student.phone = payload.phone
    if payload.department_id is not None:
        student.department_id = payload.department_id
    if payload.course_id is not None:
        student.course_id = payload.course_id
    if payload.semester is not None:
        student.semester = payload.semester
    if payload.section is not None:
        student.section = payload.section.strip()
    if payload.profile_picture_base64:
        student.profile_picture_url = _save_profile_picture(payload.profile_picture_base64, student.roll_number)
    if payload.is_active is not None and student.user:
        student.user.is_active = payload.is_active
    if payload.biometric_consent_given is not None:
        student.biometric_consent_given = payload.biometric_consent_given
        if payload.biometric_consent_given and not student.biometric_consent_at:
            student.biometric_consent_at = datetime.now(timezone.utc)

    write_audit_log(
        db,
        actor=current_user,
        action="STUDENT_UPDATED",
        resource_type="student",
        resource_id=student.id,
        before_state=before,
        after_state={"full_name": student.full_name, "roll_number": student.roll_number, "semester": student.semester},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(student)
    return _student_to_out(student, db)


@router.delete("/{student_id}", status_code=status.HTTP_200_OK)
def delete_student(
    student_id: int,
    request: Request,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    user = db.query(User).filter(User.id == student.user_id).first()
    write_audit_log(
        db,
        actor=current_user,
        action="STUDENT_DELETED",
        resource_type="student",
        resource_id=student.id,
        before_state={"roll_number": student.roll_number, "email": student.email},
        ip_address=request.client.host if request.client else None,
    )
    if user:
        db.delete(user)  # cascades to student, enrollments, face_embeddings, attendance_records
    else:
        db.delete(student)
    db.commit()
    return {"message": "Student deleted successfully"}
