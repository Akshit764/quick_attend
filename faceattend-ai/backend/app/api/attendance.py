from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.models import (
    AttendanceRecord,
    AttendanceSession,
    ClassRoom,
    Enrollment,
    Student,
    Subject,
    Teacher,
    User,
)
from app.schemas.schemas import (
    AttendanceRecordOut,
    ManualMarkRequest,
    SessionOut,
    StartSessionRequest,
    UpdateAttendanceRequest,
)
from app.services.audit import write_audit_log
from app.services.reports_service import (
    build_report_data,
    export_report_csv,
    export_report_pdf,
    export_report_xlsx,
    query_attendance_records,
)
from app.services.settings_service import get_runtime_biometric_config
from app.services.websocket_manager import ws_manager


router = APIRouter(prefix="/attendance", tags=["Attendance"])


def _teacher_class_ids(user: User, db: Session) -> Optional[list[int]]:
    if not user.role or user.role.name.upper() == "ADMIN":
        return None
    if user.role.name.upper() == "TEACHER" and user.teacher_profile:
        tid = user.teacher_profile.id
        c1 = [c.id for c in db.query(ClassRoom).filter(ClassRoom.teacher_id == tid).all()]
        c2 = [s.class_id for s in db.query(Subject).filter(Subject.teacher_id == tid).all()]
        return list(set(c1 + c2))
    return []


def _record_to_out(r: AttendanceRecord) -> AttendanceRecordOut:
    return AttendanceRecordOut(
        id=r.id,
        student_id=r.student_id,
        student_name=r.student.full_name if r.student else "",
        roll_number=r.student.roll_number if r.student else "",
        class_id=r.class_id,
        class_name=r.classroom.name if r.classroom else "",
        subject_id=r.subject_id,
        subject_name=r.subject.name if r.subject else "",
        session_id=r.session_id,
        session_name=r.session.session_name if r.session else "",
        attendance_date=r.attendance_date,
        attendance_time=r.attendance_time,
        status=r.status,
        recognition_method=r.recognition_method,
        verification_status=r.verification_status,
        confidence_score=r.confidence_score,
        liveness_score=r.liveness_score,
        notes=r.notes,
        created_at=r.created_at,
    )


def _session_to_out(s: AttendanceSession, db: Session) -> SessionOut:
    present_cnt = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.session_id == s.id,
            AttendanceRecord.status.in_(["Present", "Late"]),
        )
        .count()
    )
    enrolled_cnt = (
        db.query(Enrollment)
        .filter(Enrollment.class_id == s.class_id, Enrollment.is_active.is_(True))
        .count()
    )
    return SessionOut(
        id=s.id,
        class_id=s.class_id,
        class_name=s.classroom.name if s.classroom else None,
        subject_id=s.subject_id,
        subject_name=s.subject.name if s.subject else None,
        teacher_id=s.teacher_id,
        teacher_name=s.teacher.user.full_name if s.teacher and s.teacher.user else None,
        session_name=s.session_name,
        session_date=s.session_date,
        start_time=s.start_time,
        end_time=s.end_time,
        status=s.status,
        similarity_threshold=s.similarity_threshold,
        liveness_required=s.liveness_required,
        present_count=present_cnt,
        total_enrolled=enrolled_cnt,
    )


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(
    class_id: Optional[int] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(require_roles("ADMIN", "TEACHER")),
    db: Session = Depends(get_db),
):
    q = db.query(AttendanceSession).options(
        joinedload(AttendanceSession.classroom),
        joinedload(AttendanceSession.subject),
        joinedload(AttendanceSession.teacher).joinedload(Teacher.user),
    )
    allowed_cids = _teacher_class_ids(current_user, db)
    if allowed_cids is not None:
        if not allowed_cids:
            return []
        q = q.filter(AttendanceSession.class_id.in_(allowed_cids))
    if class_id:
        q = q.filter(AttendanceSession.class_id == class_id)
    if status_filter:
        q = q.filter(AttendanceSession.status == status_filter)

    sessions = q.order_by(AttendanceSession.start_time.desc()).limit(100).all()
    return [_session_to_out(s, db) for s in sessions]


@router.post("/start", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def start_attendance_session(
    request: Request,
    payload: StartSessionRequest,
    current_user: User = Depends(require_roles("ADMIN", "TEACHER")),
    db: Session = Depends(get_db),
):
    cls = db.query(ClassRoom).filter(ClassRoom.id == payload.class_id).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Class not found")

    subj = db.query(Subject).filter(Subject.id == payload.subject_id, Subject.class_id == cls.id).first()
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found in the selected class")

    if current_user.role.name.upper() == "TEACHER":
        allowed = _teacher_class_ids(current_user, db) or []
        if cls.id not in allowed:
            raise HTTPException(status_code=403, detail="You are not assigned to this class")

    cfg = get_runtime_biometric_config(db)
    s_date = payload.session_date or date.today()
    s_name = (payload.session_name or f"{subj.code} Lecture - {s_date.isoformat()}").strip()

    session = AttendanceSession(
        class_id=cls.id,
        subject_id=subj.id,
        teacher_id=current_user.teacher_profile.id if current_user.teacher_profile else subj.teacher_id or cls.teacher_id,
        session_name=s_name,
        session_date=s_date,
        start_time=datetime.now(timezone.utc),
        status="ACTIVE",
        similarity_threshold=payload.similarity_threshold or cfg["face_similarity_threshold"],
        liveness_required=payload.liveness_required if payload.liveness_required is not None else cfg["liveness_required"],
    )
    db.add(session)
    db.flush()

    write_audit_log(
        db,
        actor=current_user,
        action="ATTENDANCE_SESSION_STARTED",
        resource_type="attendance_session",
        resource_id=session.id,
        after_state={"class_id": cls.id, "subject_id": subj.id, "session_name": s_name},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(session)
    return _session_to_out(session, db)


@router.post("/{session_id}/end", response_model=SessionOut)
async def end_attendance_session(
    session_id: int,
    request: Request,
    mark_remaining_absent: bool = Query(default=True),
    current_user: User = Depends(require_roles("ADMIN", "TEACHER")),
    db: Session = Depends(get_db),
):
    session = db.query(AttendanceSession).filter(AttendanceSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    allowed = _teacher_class_ids(current_user, db)
    if allowed is not None and session.class_id not in allowed:
        raise HTTPException(status_code=403, detail="Not authorized for this session")

    now = datetime.now(timezone.utc)
    absent_marked = 0
    if mark_remaining_absent:
        enrolled = (
            db.query(Enrollment)
            .filter(Enrollment.class_id == session.class_id, Enrollment.is_active.is_(True))
            .all()
        )
        existing_sids = {
            r.student_id
            for r in db.query(AttendanceRecord).filter(AttendanceRecord.session_id == session.id).all()
        }
        for enr in enrolled:
            if enr.student_id not in existing_sids:
                db.add(
                    AttendanceRecord(
                        student_id=enr.student_id,
                        class_id=session.class_id,
                        subject_id=session.subject_id,
                        session_id=session.id,
                        attendance_date=session.session_date,
                        attendance_time=now,
                        status="Absent",
                        recognition_method="MANUAL_TEACHER",
                        verification_status="VERIFIED",
                        marked_by_user_id=current_user.id,
                        notes="Auto-marked absent when session ended",
                    )
                )
                absent_marked += 1

    session.status = "COMPLETED"
    session.end_time = now
    write_audit_log(
        db,
        actor=current_user,
        action="ATTENDANCE_SESSION_ENDED",
        resource_type="attendance_session",
        resource_id=session.id,
        after_state={"absent_marked": absent_marked},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(session)

    await ws_manager.broadcast(
        session.id,
        {"event": "SESSION_ENDED", "session_id": session.id, "absent_marked": absent_marked},
    )
    return _session_to_out(session, db)


@router.post("/mark", response_model=AttendanceRecordOut, status_code=status.HTTP_201_CREATED)
async def mark_attendance_manual(
    request: Request,
    payload: ManualMarkRequest,
    current_user: User = Depends(require_roles("ADMIN", "TEACHER")),
    db: Session = Depends(get_db),
):
    session = db.query(AttendanceSession).filter(AttendanceSession.id == payload.session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Attendance session not found")

    allowed = _teacher_class_ids(current_user, db)
    if allowed is not None and session.class_id not in allowed:
        raise HTTPException(status_code=403, detail="Not authorized to mark attendance for this class")

    student = db.query(Student).filter(Student.id == payload.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    enrolled = (
        db.query(Enrollment)
        .filter(
            Enrollment.student_id == student.id,
            Enrollment.class_id == session.class_id,
            Enrollment.is_active.is_(True),
        )
        .first()
    )
    if not enrolled:
        raise HTTPException(status_code=400, detail="Student is not enrolled in this session's class")

    existing = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.student_id == student.id,
            AttendanceRecord.session_id == session.id,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Duplicate prevented: Attendance already marked ({existing.status}) for {student.full_name} in this session.",
        )

    now = datetime.now(timezone.utc)
    record = AttendanceRecord(
        student_id=student.id,
        class_id=session.class_id,
        subject_id=session.subject_id,
        session_id=session.id,
        attendance_date=session.session_date,
        attendance_time=now,
        status=payload.status,
        recognition_method=payload.recognition_method,
        verification_status="TEACHER_OVERRIDE" if payload.recognition_method == "MANUAL_TEACHER" else "VERIFIED",
        marked_by_user_id=current_user.id,
        notes=payload.reason or "Manual teacher verification",
    )
    db.add(record)
    db.flush()

    write_audit_log(
        db,
        actor=current_user,
        action="ATTENDANCE_MARKED_MANUAL",
        resource_type="attendance_record",
        resource_id=record.id,
        reason=payload.reason or "Manual teacher verification",
        after_state={"student_id": student.id, "session_id": session.id, "status": payload.status},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    loaded = (
        db.query(AttendanceRecord)
        .options(
            joinedload(AttendanceRecord.student),
            joinedload(AttendanceRecord.classroom),
            joinedload(AttendanceRecord.subject),
            joinedload(AttendanceRecord.session),
        )
        .filter(AttendanceRecord.id == record.id)
        .first()
    )

    await ws_manager.broadcast(
        session.id,
        {
            "event": "ATTENDANCE_MARKED",
            "session_id": session.id,
            "student_id": student.id,
            "student_name": student.full_name,
            "roll_number": student.roll_number,
            "status": payload.status,
            "method": payload.recognition_method,
        },
    )
    return _record_to_out(loaded)


@router.put("/{record_id}", response_model=AttendanceRecordOut)
def correct_attendance_record(
    record_id: int,
    request: Request,
    payload: UpdateAttendanceRequest,
    current_user: User = Depends(require_roles("ADMIN", "TEACHER")),
    db: Session = Depends(get_db),
):
    record = (
        db.query(AttendanceRecord)
        .options(
            joinedload(AttendanceRecord.student),
            joinedload(AttendanceRecord.classroom),
            joinedload(AttendanceRecord.subject),
            joinedload(AttendanceRecord.session),
        )
        .filter(AttendanceRecord.id == record_id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Attendance record not found")

    allowed = _teacher_class_ids(current_user, db)
    if allowed is not None and record.class_id not in allowed:
        raise HTTPException(status_code=403, detail="Not authorized to modify records for this class")

    before_state = {"status": record.status, "verification_status": record.verification_status}
    record.status = payload.status
    record.verification_status = "TEACHER_OVERRIDE"
    record.notes = payload.reason
    record.marked_by_user_id = current_user.id

    write_audit_log(
        db,
        actor=current_user,
        action="ATTENDANCE_CORRECTED",
        resource_type="attendance_record",
        resource_id=record.id,
        reason=payload.reason,
        before_state=before_state,
        after_state={"status": record.status, "verification_status": record.verification_status},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(record)
    return _record_to_out(record)


@router.get("", response_model=list[AttendanceRecordOut])
def list_attendance_records(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    student_id: Optional[int] = None,
    class_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    session_id: Optional[int] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role_name = current_user.role.name.upper()
    allowed_cids: Optional[list[int]] = None
    if role_name == "STUDENT":
        if not current_user.student_profile:
            return []
        student_id = current_user.student_profile.id
    elif role_name == "TEACHER":
        allowed_cids = _teacher_class_ids(current_user, db)

    records = query_attendance_records(
        db,
        start_date=start_date,
        end_date=end_date,
        student_id=student_id,
        class_id=class_id,
        subject_id=subject_id,
        status=status_filter,
        allowed_class_ids=allowed_cids,
    )
    if session_id:
        records = [r for r in records if r.session_id == session_id]
    return [_record_to_out(r) for r in records]


@router.get("/student/{student_id}")
def get_student_attendance_summary(
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role_name = current_user.role.name.upper()
    if role_name == "STUDENT":
        if not current_user.student_profile or current_user.student_profile.id != student_id:
            raise HTTPException(status_code=403, detail="Students can only access their own attendance")

    student = (
        db.query(Student)
        .options(joinedload(Student.department), joinedload(Student.course))
        .filter(Student.id == student_id)
        .first()
    )
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    enrollments = (
        db.query(Enrollment)
        .options(joinedload(Enrollment.classroom))
        .filter(Enrollment.student_id == student_id, Enrollment.is_active.is_(True))
        .all()
    )
    report = build_report_data(db, student_id=student_id)

    return {
        "student": {
            "id": student.id,
            "full_name": student.full_name,
            "roll_number": student.roll_number,
            "email": student.email,
            "phone": student.phone,
            "department_name": student.department.name if student.department else None,
            "course_name": student.course.name if student.course else None,
            "semester": student.semester,
            "section": student.section,
            "face_registered": student.face_registered,
            "biometric_consent_given": student.biometric_consent_given,
            "profile_picture_url": student.profile_picture_url,
        },
        "enrolled_classes": [
            {
                "id": e.classroom.id,
                "name": e.classroom.name,
                "code": e.classroom.code,
                "semester": e.classroom.semester,
                "section": e.classroom.section,
            }
            for e in enrollments
            if e.classroom
        ],
        "summary": report["summary"],
        "subject_wise": report["subject_wise"],
        "history": report["records"],
    }


@router.get("/reports")
def get_attendance_reports(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    student_id: Optional[int] = None,
    class_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    department_id: Optional[int] = None,
    semester: Optional[int] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(require_roles("ADMIN", "TEACHER")),
    db: Session = Depends(get_db),
):
    allowed_cids = _teacher_class_ids(current_user, db)
    return build_report_data(
        db,
        start_date=start_date,
        end_date=end_date,
        student_id=student_id,
        class_id=class_id,
        subject_id=subject_id,
        department_id=department_id,
        semester=semester,
        status=status_filter,
        allowed_class_ids=allowed_cids,
    )


@router.get("/reports/export")
def export_attendance_reports(
    format: Literal["xlsx", "csv", "pdf"] = Query(default="csv"),
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    student_id: Optional[int] = None,
    class_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    department_id: Optional[int] = None,
    semester: Optional[int] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(require_roles("ADMIN", "TEACHER")),
    db: Session = Depends(get_db),
):
    allowed_cids = _teacher_class_ids(current_user, db)
    report = build_report_data(
        db,
        start_date=start_date,
        end_date=end_date,
        student_id=student_id,
        class_id=class_id,
        subject_id=subject_id,
        department_id=department_id,
        semester=semester,
        status=status_filter,
        allowed_class_ids=allowed_cids,
    )

    if format == "csv":
        data = export_report_csv(report)
        return Response(
            content=data,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=attendance_report.csv"},
        )
    if format == "xlsx":
        data = export_report_xlsx(report)
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=attendance_report.xlsx"},
        )
    data = export_report_pdf(report)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=attendance_report.pdf"},
    )
