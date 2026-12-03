from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- Auth ----------
class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4, max_length=128)


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    role: Literal["ADMIN", "TEACHER", "STUDENT"] = "STUDENT"
    roll_number: Optional[str] = None
    employee_id: Optional[str] = None
    phone: Optional[str] = None
    department_id: Optional[int] = None
    course_id: Optional[int] = None
    semester: int = 1
    section: str = "A"


class RefreshRequest(BaseModel):
    refresh_token: str


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    teacher_id: Optional[int] = None
    student_id: Optional[int] = None
    last_login_at: Optional[datetime] = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserSummary


# ---------- Academic Catalog ----------
class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    code: str = Field(min_length=2, max_length=20)
    description: Optional[str] = None


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    description: Optional[str] = None


class CourseCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    code: str = Field(min_length=2, max_length=30)
    department_id: int
    total_semesters: int = Field(default=8, ge=1, le=12)


class CourseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    department_id: int
    total_semesters: int


class TeacherCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(default="Teacher@123", min_length=6, max_length=128)
    employee_id: str = Field(min_length=2, max_length=50)
    phone: Optional[str] = None
    department_id: Optional[int] = None
    designation: Optional[str] = "Lecturer"


class TeacherUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    department_id: Optional[int] = None
    designation: Optional[str] = None
    is_active: Optional[bool] = None


class TeacherOut(BaseModel):
    id: int
    user_id: int
    full_name: str
    email: str
    employee_id: str
    phone: Optional[str] = None
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    designation: Optional[str] = None
    is_active: bool
    created_at: datetime


# ---------- Students ----------
class StudentCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    roll_number: str = Field(min_length=2, max_length=60)
    email: EmailStr
    password: str = Field(default="Student@123", min_length=6, max_length=128)
    phone: Optional[str] = None
    department_id: Optional[int] = None
    course_id: Optional[int] = None
    semester: int = Field(default=1, ge=1, le=12)
    section: str = Field(default="A", min_length=1, max_length=20)
    profile_picture_base64: Optional[str] = None
    class_ids: list[int] = Field(default_factory=list)
    biometric_consent_given: bool = False


class StudentUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    roll_number: Optional[str] = Field(default=None, min_length=2, max_length=60)
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    department_id: Optional[int] = None
    course_id: Optional[int] = None
    semester: Optional[int] = Field(default=None, ge=1, le=12)
    section: Optional[str] = None
    profile_picture_base64: Optional[str] = None
    is_active: Optional[bool] = None
    biometric_consent_given: Optional[bool] = None


class StudentOut(BaseModel):
    id: int
    user_id: int
    roll_number: str
    full_name: str
    email: str
    phone: Optional[str] = None
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    course_id: Optional[int] = None
    course_name: Optional[str] = None
    semester: int
    section: str
    profile_picture_url: Optional[str] = None
    biometric_consent_given: bool
    biometric_consent_at: Optional[datetime] = None
    face_registered: bool
    embedding_count: int = 0
    enrolled_class_ids: list[int] = Field(default_factory=list)
    is_active: bool = True
    created_at: datetime
    updated_at: datetime


# ---------- Classes & Subjects ----------
class ClassCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    code: str = Field(min_length=2, max_length=40)
    department_id: Optional[int] = None
    course_id: Optional[int] = None
    semester: int = Field(default=1, ge=1, le=12)
    section: str = Field(default="A", min_length=1, max_length=20)
    academic_year: str = "2026-2027"
    teacher_id: Optional[int] = None


class ClassUpdate(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    department_id: Optional[int] = None
    course_id: Optional[int] = None
    semester: Optional[int] = Field(default=None, ge=1, le=12)
    section: Optional[str] = None
    academic_year: Optional[str] = None
    teacher_id: Optional[int] = None


class ClassOut(BaseModel):
    id: int
    name: str
    code: str
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    course_id: Optional[int] = None
    course_name: Optional[str] = None
    semester: int
    section: str
    academic_year: str
    teacher_id: Optional[int] = None
    teacher_name: Optional[str] = None
    student_count: int = 0
    subject_count: int = 0
    created_at: datetime


class SubjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    code: str = Field(min_length=2, max_length=40)
    class_id: int
    teacher_id: Optional[int] = None
    credits: int = Field(default=3, ge=1, le=10)


class SubjectUpdate(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    class_id: Optional[int] = None
    teacher_id: Optional[int] = None
    credits: Optional[int] = Field(default=None, ge=1, le=10)


class SubjectOut(BaseModel):
    id: int
    name: str
    code: str
    class_id: int
    class_name: Optional[str] = None
    teacher_id: Optional[int] = None
    teacher_name: Optional[str] = None
    credits: int
    created_at: datetime


class EnrollmentRequest(BaseModel):
    student_ids: list[int]
    class_id: int


# ---------- Face Registration & Recognition ----------
class FaceCaptureItem(BaseModel):
    image_base64: str
    angle_label: str = Field(default="front", max_length=40)


class FaceRegisterRequest(BaseModel):
    student_id: int
    consent_given: bool
    re_enroll: bool = False
    images: list[FaceCaptureItem] = Field(min_length=1, max_length=10)


class FaceQualityCheckRequest(BaseModel):
    image_base64: str


class FaceRegisterResponse(BaseModel):
    student_id: int
    student_name: str
    roll_number: str
    embeddings_stored: int
    average_quality: float
    raw_images_stored: bool
    retention_expires_at: datetime
    message: str


class FaceRecognizeRequest(BaseModel):
    session_id: int
    image_base64: str
    liveness_frames_base64: list[str] = Field(default_factory=list, max_length=8)


class DetectedFaceRecognition(BaseModel):
    box: tuple[int, int, int, int]  # top, right, bottom, left
    recognition_status: Literal[
        "MARKED",
        "DUPLICATE",
        "UNKNOWN",
        "LOW_CONFIDENCE",
        "LIVENESS_FAILED",
        "NOT_ENROLLED",
    ]
    student_id: Optional[int] = None
    student_name: Optional[str] = None
    roll_number: Optional[str] = None
    confidence: float = 0.0
    distance: Optional[float] = None
    liveness_passed: bool = False
    liveness_score: float = 0.0
    attendance_status: Optional[str] = None
    message: str


class FaceRecognizeResponse(BaseModel):
    session_id: int
    image_width: int
    image_height: int
    faces_detected: int
    present_count: int
    enrolled_count: int
    results: list[DetectedFaceRecognition]
    liveness_details: Optional[dict[str, Any]] = None


# ---------- Attendance ----------
class StartSessionRequest(BaseModel):
    class_id: int
    subject_id: int
    session_name: Optional[str] = None
    session_date: Optional[date] = None
    similarity_threshold: Optional[float] = Field(default=None, ge=0.30, le=0.95)
    liveness_required: Optional[bool] = None


class SessionOut(BaseModel):
    id: int
    class_id: int
    class_name: Optional[str] = None
    subject_id: int
    subject_name: Optional[str] = None
    teacher_id: Optional[int] = None
    teacher_name: Optional[str] = None
    session_name: str
    session_date: date
    start_time: datetime
    end_time: Optional[datetime] = None
    status: str
    similarity_threshold: float
    liveness_required: bool
    present_count: int = 0
    total_enrolled: int = 0


class ManualMarkRequest(BaseModel):
    session_id: int
    student_id: int
    status: Literal["Present", "Absent", "Late", "Excused"] = "Present"
    recognition_method: Literal["MANUAL_TEACHER", "NON_BIOMETRIC_PIN", "FACE_AI"] = "MANUAL_TEACHER"
    reason: Optional[str] = None


class UpdateAttendanceRequest(BaseModel):
    status: Literal["Present", "Absent", "Late", "Excused"]
    reason: str = Field(min_length=3, max_length=500)


class AttendanceRecordOut(BaseModel):
    id: int
    student_id: int
    student_name: str
    roll_number: str
    class_id: int
    class_name: str
    subject_id: int
    subject_name: str
    session_id: int
    session_name: str
    attendance_date: date
    attendance_time: datetime
    status: str
    recognition_method: str
    verification_status: str
    confidence_score: Optional[float] = None
    liveness_score: Optional[float] = None
    notes: Optional[str] = None
    created_at: datetime


# ---------- Settings & Audit ----------
class SettingUpdateItem(BaseModel):
    key: str
    value: str


class SettingsUpdateRequest(BaseModel):
    settings: list[SettingUpdateItem]


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_user_id: Optional[int] = None
    actor_email: Optional[str] = None
    actor_role: Optional[str] = None
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    reason: Optional[str] = None
    before_state: Optional[dict[str, Any]] = None
    after_state: Optional[dict[str, Any]] = None
    ip_address: Optional[str] = None
    created_at: datetime
