from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.deps import require_roles
from app.core.limiter import limiter
from app.core.security import decrypt_embedding, encrypt_embedding
from app.db.session import get_db
from app.ml.face_engine import get_face_engine
from app.models.models import (
    AttendanceRecord,
    AttendanceSession,
    ClassRoom,
    Enrollment,
    FaceEmbedding,
    Student,
    Subject,
    User,
)
from app.schemas.schemas import (
    DetectedFaceRecognition,
    FaceQualityCheckRequest,
    FaceRecognizeRequest,
    FaceRecognizeResponse,
    FaceRegisterRequest,
    FaceRegisterResponse,
)
from app.services.audit import write_audit_log
from app.services.settings_service import get_runtime_biometric_config
from app.services.websocket_manager import ws_manager


router = APIRouter(prefix="/face", tags=["Face Recognition"])
settings = get_settings()


def _teacher_owns_session(user: User, session: AttendanceSession, db: Session) -> bool:
    if user.role and user.role.name.upper() == "ADMIN":
        return True
    if not user.teacher_profile:
        return False
    tid = user.teacher_profile.id
    if session.teacher_id == tid:
        return True
    cls = db.query(ClassRoom).filter(ClassRoom.id == session.class_id).first()
    subj = db.query(Subject).filter(Subject.id == session.subject_id).first()
    return (cls is not None and cls.teacher_id == tid) or (subj is not None and subj.teacher_id == tid)


@router.post("/quality-check")
def check_face_quality(
    payload: FaceQualityCheckRequest,
    current_user: User = Depends(require_roles("ADMIN", "TEACHER")),
    db: Session = Depends(get_db),
):
    engine = get_face_engine()
    try:
        analysis = engine.analyze_image(payload.image_base64, num_jitters=0)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    cfg = get_runtime_biometric_config(db)
    min_q = cfg["face_min_quality_score"]

    if analysis.face_count == 0:
        return {
            "face_count": 0,
            "valid": False,
            "quality_score": 0.0,
            "issues": ["No face detected in frame"],
            "box": None,
            "image_width": analysis.image_width,
            "image_height": analysis.image_height,
        }
    if analysis.face_count > 1:
        return {
            "face_count": analysis.face_count,
            "valid": False,
            "quality_score": 0.0,
            "issues": ["Multiple faces detected. Ensure only one person is visible."],
            "box": analysis.faces[0].box,
            "image_width": analysis.image_width,
            "image_height": analysis.image_height,
        }

    face = analysis.faces[0]
    valid = face.quality_score >= min_q
    issues = list(face.issues)
    if not valid and not issues:
        issues.append(f"Quality score {face.quality_score:.2f} below minimum {min_q:.2f}")

    return {
        "face_count": 1,
        "valid": valid,
        "quality_score": face.quality_score,
        "issues": issues,
        "box": face.box,
        "ear": face.ear,
        "image_width": analysis.image_width,
        "image_height": analysis.image_height,
    }


@router.post("/register", response_model=FaceRegisterResponse)
def register_student_face(
    request: Request,
    payload: FaceRegisterRequest,
    current_user: User = Depends(require_roles("ADMIN", "TEACHER")),
    db: Session = Depends(get_db),
):
    if not payload.consent_given:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Informed biometric consent must be explicitly granted before face enrollment.",
        )

    student = db.query(Student).filter(Student.id == payload.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    existing_active = (
        db.query(FaceEmbedding)
        .filter(FaceEmbedding.student_id == student.id, FaceEmbedding.is_active.is_(True))
        .all()
    )
    if existing_active and not payload.re_enroll:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Student already has registered face embeddings. Enable re-enrollment to replace them.",
        )

    engine = get_face_engine()
    cfg = get_runtime_biometric_config(db)
    min_quality = cfg["face_min_quality_score"]
    store_raw = cfg["store_raw_face_images"]
    retention_days = cfg["biometric_retention_days"]

    extracted_items: list[tuple[bytes, str, float, str, Optional[str]]] = []
    qualities: list[float] = []

    for idx, item in enumerate(payload.images):
        try:
            analysis = engine.analyze_image(item.image_base64, num_jitters=1)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Image {idx + 1}: {exc}")

        if analysis.face_count == 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Image {idx + 1} ({item.angle_label}): No face detected. Ensure face is clearly visible.",
            )
        if analysis.face_count > 1:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Image {idx + 1} ({item.angle_label}): Multiple faces detected. Exactly one face is required.",
            )

        face = analysis.faces[0]
        if face.quality_score < min_quality:
            issue_txt = "; ".join(face.issues) if face.issues else "Insufficient sharpness or lighting"
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Image {idx + 1} ({item.angle_label}) failed quality check ({face.quality_score:.2f} < {min_quality:.2f}): {issue_txt}",
            )

        encrypted_blob, emb_hash = encrypt_embedding(face.embedding)
        raw_path: Optional[str] = None
        if store_raw:
            raw_dir = os.path.join(settings.UPLOAD_DIR, "biometric_raw", str(student.id))
            os.makedirs(raw_dir, exist_ok=True)
            import cv2

            bgr = engine.decode_image(item.image_base64)
            fname = f"{item.angle_label}_{uuid.uuid4().hex[:8]}.jpg"
            full_path = os.path.join(raw_dir, fname)
            cv2.imwrite(full_path, bgr)
            raw_path = full_path

        extracted_items.append((encrypted_blob, emb_hash, face.quality_score, item.angle_label, raw_path))
        qualities.append(face.quality_score)

    if existing_active and payload.re_enroll:
        for old in existing_active:
            old.is_active = False

    now = datetime.now(timezone.utc)
    retention_expires_at = now + timedelta(days=retention_days)

    for encrypted_blob, emb_hash, q_score, angle_label, raw_path in extracted_items:
        db.add(
            FaceEmbedding(
                student_id=student.id,
                encrypted_embedding=encrypted_blob,
                embedding_hash=emb_hash,
                model_name=engine.model_name,
                quality_score=q_score,
                angle_label=angle_label,
                raw_image_path=raw_path,
                consent_version="v1.0",
                retention_expires_at=retention_expires_at,
                is_active=True,
            )
        )

    student.biometric_consent_given = True
    student.biometric_consent_at = now
    student.face_registered = True

    write_audit_log(
        db,
        actor=current_user,
        action="FACE_REENROLLED" if payload.re_enroll and existing_active else "FACE_REGISTERED",
        resource_type="student",
        resource_id=student.id,
        after_state={
            "embeddings_stored": len(extracted_items),
            "avg_quality": round(sum(qualities) / len(qualities), 4),
            "raw_images_stored": store_raw,
        },
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    avg_q = round(sum(qualities) / len(qualities), 4)
    return FaceRegisterResponse(
        student_id=student.id,
        student_name=student.full_name,
        roll_number=student.roll_number,
        embeddings_stored=len(extracted_items),
        average_quality=avg_q,
        raw_images_stored=store_raw,
        retention_expires_at=retention_expires_at,
        message=f"Successfully enrolled {len(extracted_items)} face embedding(s) for {student.full_name}.",
    )


@router.post("/recognize", response_model=FaceRecognizeResponse)
@limiter.limit(settings.RATE_LIMIT_RECOGNIZE)
async def recognize_and_mark(
    request: Request,
    payload: FaceRecognizeRequest,
    current_user: User = Depends(require_roles("ADMIN", "TEACHER")),
    db: Session = Depends(get_db),
):
    session = (
        db.query(AttendanceSession)
        .options(joinedload(AttendanceSession.classroom), joinedload(AttendanceSession.subject))
        .filter(AttendanceSession.id == payload.session_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Attendance session not found")
    if session.status != "ACTIVE":
        raise HTTPException(status_code=400, detail="Attendance session is not active")
    if not _teacher_owns_session(current_user, session, db):
        raise HTTPException(status_code=403, detail="You are not authorized for this class session")

    engine = get_face_engine()
    cfg = get_runtime_biometric_config(db)
    threshold = session.similarity_threshold or cfg["face_similarity_threshold"]
    liveness_required = session.liveness_required and cfg["liveness_required"]
    liveness_min = cfg["liveness_min_score"]
    late_grace = cfg["attendance_late_grace_minutes"]

    try:
        analysis = engine.analyze_image(payload.image_base64, num_jitters=1)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    enrolled_ids = {
        e.student_id
        for e in db.query(Enrollment)
        .filter(Enrollment.class_id == session.class_id, Enrollment.is_active.is_(True))
        .all()
    }
    present_count = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.session_id == session.id,
            AttendanceRecord.status.in_(["Present", "Late"]),
        )
        .count()
    )

    if analysis.face_count == 0:
        return FaceRecognizeResponse(
            session_id=session.id,
            image_width=analysis.image_width,
            image_height=analysis.image_height,
            faces_detected=0,
            present_count=present_count,
            enrolled_count=len(enrolled_ids),
            results=[],
            liveness_details=None,
        )

    # Anti-spoofing liveness verification
    liveness_frames = [*payload.liveness_frames_base64, payload.image_base64] if payload.liveness_frames_base64 else [payload.image_base64]
    liveness = engine.check_liveness(liveness_frames, min_score=liveness_min)
    liveness_dict = {
        "is_live": liveness.is_live,
        "liveness_score": liveness.liveness_score,
        "texture_score": liveness.texture_score,
        "color_score": liveness.color_score,
        "motion_score": liveness.motion_score,
        "blink_or_micro_movement": liveness.blink_or_micro_movement,
        "reason": liveness.reason,
    }

    # Load active, non-expired embeddings
    now = datetime.now(timezone.utc)
    active_embeddings = (
        db.query(FaceEmbedding)
        .options(joinedload(FaceEmbedding.student))
        .filter(FaceEmbedding.is_active.is_(True))
        .all()
    )

    gallery: list[tuple[Student, list]] = []
    by_student: dict[int, tuple[Student, list]] = {}
    for row in active_embeddings:
        if row.retention_expires_at:
            exp = row.retention_expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp < now:
                continue
        if not row.student:
            continue
        vec = decrypt_embedding(row.encrypted_embedding, row.embedding_hash)
        if row.student_id not in by_student:
            by_student[row.student_id] = (row.student, [])
        by_student[row.student_id][1].append(vec)
    gallery = list(by_student.values())

    results: list[DetectedFaceRecognition] = []
    for face in analysis.faces:
        best_student: Optional[Student] = None
        best_conf = 0.0
        best_dist = 999.0

        for student, vectors in gallery:
            for vec in vectors:
                conf, dist = engine.compute_similarity(face.embedding, vec)
                if conf > best_conf:
                    best_conf = conf
                    best_dist = dist
                    best_student = student

        if not best_student or best_conf < threshold:
            status_code = "LOW_CONFIDENCE" if best_conf >= 0.40 else "UNKNOWN"
            msg = (
                f"Low confidence match ({best_conf:.0%}); rejected for security."
                if status_code == "LOW_CONFIDENCE"
                else "Unknown face detected — not registered in system."
            )
            results.append(
                DetectedFaceRecognition(
                    box=face.box,
                    recognition_status=status_code,
                    confidence=best_conf,
                    distance=best_dist if best_student else None,
                    liveness_passed=liveness.is_live,
                    liveness_score=liveness.liveness_score,
                    message=msg,
                )
            )
            continue

        if best_student.id not in enrolled_ids:
            results.append(
                DetectedFaceRecognition(
                    box=face.box,
                    recognition_status="NOT_ENROLLED",
                    student_id=best_student.id,
                    student_name=best_student.full_name,
                    roll_number=best_student.roll_number,
                    confidence=best_conf,
                    distance=best_dist,
                    liveness_passed=liveness.is_live,
                    liveness_score=liveness.liveness_score,
                    message=f"{best_student.full_name} ({best_student.roll_number}) is not enrolled in this class.",
                )
            )
            continue

        if liveness_required and not liveness.is_live:
            results.append(
                DetectedFaceRecognition(
                    box=face.box,
                    recognition_status="LIVENESS_FAILED",
                    student_id=best_student.id,
                    student_name=best_student.full_name,
                    roll_number=best_student.roll_number,
                    confidence=best_conf,
                    distance=best_dist,
                    liveness_passed=False,
                    liveness_score=liveness.liveness_score,
                    message=f"Liveness check failed: {liveness.reason}",
                )
            )
            continue

        existing = (
            db.query(AttendanceRecord)
            .filter(
                AttendanceRecord.student_id == best_student.id,
                AttendanceRecord.session_id == session.id,
            )
            .first()
        )
        if existing:
            results.append(
                DetectedFaceRecognition(
                    box=face.box,
                    recognition_status="DUPLICATE",
                    student_id=best_student.id,
                    student_name=best_student.full_name,
                    roll_number=best_student.roll_number,
                    confidence=best_conf,
                    distance=best_dist,
                    liveness_passed=liveness.is_live,
                    liveness_score=liveness.liveness_score,
                    attendance_status=existing.status,
                    message=f"Attendance already marked ({existing.status}) for {best_student.full_name}.",
                )
            )
            continue

        # Determine Present vs Late based on grace window from session start
        start_time = session.start_time
        if start_time.tzinfo is None:
            start_time = start_time.replace(tzinfo=timezone.utc)
        elapsed_min = (now - start_time).total_seconds() / 60.0
        att_status = "Late" if elapsed_min > late_grace else "Present"

        record = AttendanceRecord(
            student_id=best_student.id,
            class_id=session.class_id,
            subject_id=session.subject_id,
            session_id=session.id,
            attendance_date=session.session_date,
            attendance_time=now,
            status=att_status,
            recognition_method="FACE_AI",
            verification_status="LIVENESS_PASSED" if liveness_required else "VERIFIED",
            confidence_score=best_conf,
            liveness_score=liveness.liveness_score,
            marked_by_user_id=current_user.id,
        )
        db.add(record)
        db.commit()
        present_count += 1

        res_item = DetectedFaceRecognition(
            box=face.box,
            recognition_status="MARKED",
            student_id=best_student.id,
            student_name=best_student.full_name,
            roll_number=best_student.roll_number,
            confidence=best_conf,
            distance=best_dist,
            liveness_passed=liveness.is_live,
            liveness_score=liveness.liveness_score,
            attendance_status=att_status,
            message=f"Marked {att_status} for {best_student.full_name} ({best_student.roll_number})",
        )
        results.append(res_item)

        await ws_manager.broadcast(
            session.id,
            {
                "event": "ATTENDANCE_MARKED",
                "session_id": session.id,
                "student_id": best_student.id,
                "student_name": best_student.full_name,
                "roll_number": best_student.roll_number,
                "status": att_status,
                "confidence": best_conf,
                "liveness_score": liveness.liveness_score,
                "present_count": present_count,
                "timestamp": now.isoformat(),
            },
        )

    return FaceRecognizeResponse(
        session_id=session.id,
        image_width=analysis.image_width,
        image_height=analysis.image_height,
        faces_detected=analysis.face_count,
        present_count=present_count,
        enrolled_count=len(enrolled_ids),
        results=results,
        liveness_details=liveness_dict,
    )


@router.delete("/{student_id}")
def delete_student_biometrics(
    student_id: int,
    request: Request,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    embeddings = db.query(FaceEmbedding).filter(FaceEmbedding.student_id == student_id).all()
    count = len(embeddings)
    for emb in embeddings:
        if emb.raw_image_path and os.path.exists(emb.raw_image_path):
            try:
                os.remove(emb.raw_image_path)
            except OSError:
                pass
        db.delete(emb)

    student.face_registered = False
    write_audit_log(
        db,
        actor=current_user,
        action="BIOMETRIC_DATA_DELETED",
        resource_type="student",
        resource_id=student.id,
        after_state={"deleted_embeddings": count},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"message": f"Deleted {count} biometric face embedding(s) for {student.full_name}"}
