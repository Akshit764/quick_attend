from __future__ import annotations

import json
import os
import shutil
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.models import (
    AttendanceRecord,
    AttendanceSession,
    AuditLog,
    ClassRoom,
    Enrollment,
    Student,
    Subject,
    SystemSetting,
    Teacher,
    User,
)
from app.schemas.schemas import AuditLogOut, SettingsUpdateRequest
from app.services.audit import write_audit_log
from app.services.reports_service import build_report_data


router = APIRouter(tags=["Dashboard, Settings & Audit"])
settings = get_settings()


@router.get("/dashboard/admin")
def get_admin_dashboard(
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    today = date.today()
    total_students = db.query(Student).count()
    total_teachers = db.query(Teacher).count()
    total_classes = db.query(ClassRoom).count()
    registered_faces = db.query(Student).filter(Student.face_registered.is_(True)).count()

    today_records = db.query(AttendanceRecord).filter(AttendanceRecord.attendance_date == today).all()
    present_today = sum(1 for r in today_records if r.status in {"Present", "Late"})
    absent_today = sum(1 for r in today_records if r.status == "Absent")
    today_total = len(today_records)
    today_pct = round((present_today / today_total) * 100.0, 2) if today_total > 0 else 0.0

    # Last 30 days analytics
    report_30 = build_report_data(db, start_date=today - timedelta(days=30), end_date=today)

    latest_records = (
        db.query(AttendanceRecord)
        .options(
            joinedload(AttendanceRecord.student),
            joinedload(AttendanceRecord.classroom),
            joinedload(AttendanceRecord.subject),
        )
        .order_by(AttendanceRecord.created_at.desc())
        .limit(8)
        .all()
    )
    new_students = (
        db.query(Student)
        .options(joinedload(Student.department))
        .order_by(Student.created_at.desc())
        .limit(6)
        .all()
    )
    recent_sessions = (
        db.query(AttendanceSession)
        .options(
            joinedload(AttendanceSession.classroom),
            joinedload(AttendanceSession.subject),
            joinedload(AttendanceSession.teacher).joinedload(Teacher.user),
        )
        .order_by(AttendanceSession.start_time.desc())
        .limit(6)
        .all()
    )

    return {
        "stats": {
            "total_students": total_students,
            "total_teachers": total_teachers,
            "total_classes": total_classes,
            "registered_faces": registered_faces,
            "present_today": present_today,
            "absent_today": absent_today,
            "attendance_percentage": report_30["summary"]["attendance_percentage"]
            if today_total == 0
            else today_pct,
        },
        "charts": {
            "daily": report_30["daily"],
            "weekly": report_30["weekly"],
            "monthly": report_30["monthly"],
            "class_wise": report_30["class_wise"],
        },
        "recent_activity": {
            "latest_attendance": [
                {
                    "id": r.id,
                    "student_name": r.student.full_name if r.student else "",
                    "roll_number": r.student.roll_number if r.student else "",
                    "class_name": r.classroom.name if r.classroom else "",
                    "subject_name": r.subject.name if r.subject else "",
                    "status": r.status,
                    "method": r.recognition_method,
                    "confidence_score": r.confidence_score,
                    "attendance_time": r.attendance_time,
                }
                for r in latest_records
            ],
            "new_students": [
                {
                    "id": s.id,
                    "full_name": s.full_name,
                    "roll_number": s.roll_number,
                    "department_name": s.department.name if s.department else None,
                    "face_registered": s.face_registered,
                    "created_at": s.created_at,
                }
                for s in new_students
            ],
            "recent_sessions": [
                {
                    "id": sess.id,
                    "session_name": sess.session_name,
                    "class_name": sess.classroom.name if sess.classroom else "",
                    "subject_name": sess.subject.name if sess.subject else "",
                    "teacher_name": sess.teacher.user.full_name if sess.teacher and sess.teacher.user else "",
                    "session_date": sess.session_date,
                    "status": sess.status,
                }
                for sess in recent_sessions
            ],
        },
    }


@router.get("/dashboard/teacher")
def get_teacher_dashboard(
    current_user: User = Depends(require_roles("TEACHER", "ADMIN")),
    db: Session = Depends(get_db),
):
    today = date.today()
    if current_user.teacher_profile:
        tid = current_user.teacher_profile.id
        classes = (
            db.query(ClassRoom)
            .options(joinedload(ClassRoom.enrollments), joinedload(ClassRoom.subjects))
            .filter(ClassRoom.teacher_id == tid)
            .all()
        )
        subj_classes = [
            s.class_id for s in db.query(Subject).filter(Subject.teacher_id == tid).all()
        ]
        if subj_classes:
            extra = (
                db.query(ClassRoom)
                .options(joinedload(ClassRoom.enrollments), joinedload(ClassRoom.subjects))
                .filter(ClassRoom.id.in_(subj_classes))
                .all()
            )
            seen = {c.id for c in classes}
            classes.extend([c for c in extra if c.id not in seen])
    else:
        classes = db.query(ClassRoom).options(joinedload(ClassRoom.enrollments), joinedload(ClassRoom.subjects)).all()

    class_ids = [c.id for c in classes]
    report = build_report_data(db, start_date=today - timedelta(days=30), end_date=today, allowed_class_ids=class_ids)
    recent_sessions = (
        db.query(AttendanceSession)
        .options(joinedload(AttendanceSession.classroom), joinedload(AttendanceSession.subject))
        .filter(AttendanceSession.class_id.in_(class_ids) if class_ids else False)
        .order_by(AttendanceSession.start_time.desc())
        .limit(8)
        .all()
    )
    return {
        "assigned_classes": [
            {
                "id": c.id,
                "name": c.name,
                "code": c.code,
                "semester": c.semester,
                "section": c.section,
                "student_count": sum(1 for e in c.enrollments if e.is_active),
                "subjects": [{"id": s.id, "name": s.name, "code": s.code} for s in c.subjects],
            }
            for c in classes
        ],
        "summary": report["summary"],
        "charts": {"daily": report["daily"], "class_wise": report["class_wise"]},
        "recent_sessions": [
            {
                "id": s.id,
                "session_name": s.session_name,
                "class_name": s.classroom.name if s.classroom else "",
                "subject_name": s.subject.name if s.subject else "",
                "session_date": s.session_date,
                "status": s.status,
            }
            for s in recent_sessions
        ],
    }


@router.get("/dashboard/student")
def get_student_dashboard(
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    if not current_user.student_profile:
        raise HTTPException(status_code=404, detail="Student profile not found")

    from app.api.attendance import get_student_attendance_summary

    return get_student_attendance_summary(current_user.student_profile.id, current_user, db)


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    action: str | None = None,
    current_user: User = Depends(require_roles("ADMIN", "TEACHER")),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action == action)
    return q.order_by(AuditLog.created_at.desc()).limit(limit).all()


@router.get("/settings")
def get_system_settings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.query(SystemSetting).order_by(SystemSetting.key).all()
    return [
        {
            "key": r.key,
            "value": r.value,
            "value_type": r.value_type,
            "description": r.description,
            "updated_at": r.updated_at,
        }
        for r in rows
    ]


@router.put("/settings")
def update_system_settings(
    request: Request,
    payload: SettingsUpdateRequest,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    updated = []
    for item in payload.settings:
        row = db.query(SystemSetting).filter(SystemSetting.key == item.key).first()
        if not row:
            row = SystemSetting(key=item.key, value=item.value, value_type="string")
            db.add(row)
        else:
            row.value = item.value
        row.updated_by_user_id = current_user.id
        updated.append(item.key)

    write_audit_log(
        db,
        actor=current_user,
        action="SETTINGS_UPDATED",
        resource_type="system_settings",
        after_state={"updated_keys": updated},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"message": "Settings updated successfully", "updated": updated}


@router.post("/backups")
def create_database_backup(
    request: Request,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    os.makedirs(settings.BACKUP_DIR, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    if settings.DATABASE_URL.startswith("sqlite:///"):
        db_path = settings.DATABASE_URL.replace("sqlite:///", "", 1)
        backup_name = f"faceattend_backup_{ts}.db"
        dest = os.path.join(settings.BACKUP_DIR, backup_name)
        shutil.copy2(db_path, dest)
    else:
        backup_name = f"faceattend_backup_{ts}.json"
        dest = os.path.join(settings.BACKUP_DIR, backup_name)
        snapshot = {
            "exported_at": ts,
            "students_count": db.query(Student).count(),
            "teachers_count": db.query(Teacher).count(),
            "classes_count": db.query(ClassRoom).count(),
            "attendance_records_count": db.query(AttendanceRecord).count(),
        }
        with open(dest, "w", encoding="utf-8") as f:
            json.dump(snapshot, f, indent=2)

    write_audit_log(
        db,
        actor=current_user,
        action="DATABASE_BACKUP_CREATED",
        resource_type="backup",
        resource_id=backup_name,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"filename": backup_name, "path": dest, "created_at": ts}


@router.get("/backups")
def list_backups(
    current_user: User = Depends(require_roles("ADMIN")),
):
    os.makedirs(settings.BACKUP_DIR, exist_ok=True)
    files = []
    for fname in sorted(os.listdir(settings.BACKUP_DIR), reverse=True):
        fpath = os.path.join(settings.BACKUP_DIR, fname)
        if os.path.isfile(fpath):
            stat = os.stat(fpath)
            files.append(
                {
                    "filename": fname,
                    "size_bytes": stat.st_size,
                    "created_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
                }
            )
    return files
