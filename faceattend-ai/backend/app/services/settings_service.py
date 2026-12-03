from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import SystemSetting


def get_setting_str(db: Session, key: str, default: str) -> str:
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    return row.value if row else default


def get_setting_float(db: Session, key: str, default: float) -> float:
    raw = get_setting_str(db, key, str(default))
    try:
        return float(raw)
    except ValueError:
        return default


def get_setting_int(db: Session, key: str, default: int) -> int:
    raw = get_setting_str(db, key, str(default))
    try:
        return int(float(raw))
    except ValueError:
        return default


def get_setting_bool(db: Session, key: str, default: bool) -> bool:
    raw = get_setting_str(db, key, str(default).lower()).strip().lower()
    return raw in {"1", "true", "yes", "on"}


def get_runtime_biometric_config(db: Session) -> dict:
    cfg = get_settings()
    return {
        "face_similarity_threshold": get_setting_float(
            db, "face_similarity_threshold", cfg.FACE_SIMILARITY_THRESHOLD
        ),
        "face_min_quality_score": get_setting_float(
            db, "face_min_quality_score", cfg.FACE_MIN_QUALITY_SCORE
        ),
        "liveness_required": get_setting_bool(db, "liveness_required", cfg.LIVENESS_REQUIRED),
        "liveness_min_score": get_setting_float(db, "liveness_min_score", cfg.LIVENESS_MIN_SCORE),
        "store_raw_face_images": get_setting_bool(
            db, "store_raw_face_images", cfg.STORE_RAW_FACE_IMAGES
        ),
        "biometric_retention_days": get_setting_int(
            db, "biometric_retention_days", cfg.BIOMETRIC_RETENTION_DAYS
        ),
        "attendance_late_grace_minutes": get_setting_int(
            db, "attendance_late_grace_minutes", 15
        ),
        "defaulter_threshold_percent": get_setting_float(
            db, "defaulter_threshold_percent", 75.0
        ),
    }
