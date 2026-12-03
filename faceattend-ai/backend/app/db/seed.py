from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.models import (
    ClassRoom,
    Course,
    Department,
    Enrollment,
    Role,
    Student,
    Subject,
    SystemSetting,
    Teacher,
    User,
)


DEFAULT_ROLES = [
    ("ADMIN", "Full system administrator"),
    ("TEACHER", "Faculty member managing classes and attendance sessions"),
    ("STUDENT", "Enrolled student viewing personal attendance and profile"),
]


def seed_initial_data(db: Session) -> None:
    """Idempotently seed core roles, settings, departments, courses, and default starter accounts."""
    settings = get_settings()

    # 1. Roles
    roles_by_name: dict[str, Role] = {}
    for role_name, desc in DEFAULT_ROLES:
        role = db.query(Role).filter(Role.name == role_name).first()
        if not role:
            role = Role(name=role_name, description=desc)
            db.add(role)
            db.flush()
        roles_by_name[role_name] = role

    # 2. System settings
    default_settings = [
        ("face_similarity_threshold", str(settings.FACE_SIMILARITY_THRESHOLD), "float", "Minimum face similarity score (0-1) required for match"),
        ("face_min_quality_score", str(settings.FACE_MIN_QUALITY_SCORE), "float", "Minimum image/face quality score during registration"),
        ("liveness_required", str(settings.LIVENESS_REQUIRED).lower(), "bool", "Require anti-spoofing liveness check before marking attendance"),
        ("liveness_min_score", str(settings.LIVENESS_MIN_SCORE), "float", "Minimum anti-spoofing liveness score (0-1)"),
        ("store_raw_face_images", str(settings.STORE_RAW_FACE_IMAGES).lower(), "bool", "Store raw captured face images on disk (requires consent)"),
        ("biometric_retention_days", str(settings.BIOMETRIC_RETENTION_DAYS), "int", "Number of days to retain biometric face embeddings"),
        ("attendance_late_grace_minutes", "15", "int", "Minutes after session start before attendance is marked Late"),
        ("defaulter_threshold_percent", "75", "float", "Attendance percentage below which students appear in defaulter list"),
    ]
    for key, val, vtype, desc in default_settings:
        existing = db.query(SystemSetting).filter(SystemSetting.key == key).first()
        if not existing:
            db.add(SystemSetting(key=key, value=val, value_type=vtype, description=desc))

    # 3. Departments & Courses (academic catalog setup if empty)
    dept = db.query(Department).filter(Department.code == "CSE").first()
    if not dept:
        dept = Department(
            name="Computer Science & Engineering",
            code="CSE",
            description="Department of Computer Science, AI & Software Engineering",
        )
        db.add(dept)
        db.flush()

    dept_ece = db.query(Department).filter(Department.code == "ECE").first()
    if not dept_ece:
        dept_ece = Department(
            name="Electronics & Communication Engineering",
            code="ECE",
            description="Department of Electronics & Embedded Systems",
        )
        db.add(dept_ece)
        db.flush()

    course = db.query(Course).filter(Course.code == "BTECH-CSE").first()
    if not course:
        course = Course(
            name="B.Tech Computer Science",
            code="BTECH-CSE",
            department_id=dept.id,
            total_semesters=8,
        )
        db.add(course)
        db.flush()

    course_aiml = db.query(Course).filter(Course.code == "BTECH-AIML").first()
    if not course_aiml:
        course_aiml = Course(
            name="B.Tech Artificial Intelligence & ML",
            code="BTECH-AIML",
            department_id=dept.id,
            total_semesters=8,
        )
        db.add(course_aiml)
        db.flush()

    # 4. Default Admin User
    admin_user = db.query(User).filter(User.email == "admin@faceattend.ai").first()
    if not admin_user:
        admin_user = User(
            email="admin@faceattend.ai",
            full_name="System Administrator",
            password_hash=hash_password("Admin@123"),
            role_id=roles_by_name["ADMIN"].id,
            is_active=True,
        )
        db.add(admin_user)
        db.flush()

    # 5. Default Teacher User + Profile
    teacher_user = db.query(User).filter(User.email == "teacher@faceattend.ai").first()
    if not teacher_user:
        teacher_user = User(
            email="teacher@faceattend.ai",
            full_name="Dr. Priya Sharma",
            password_hash=hash_password("Teacher@123"),
            role_id=roles_by_name["TEACHER"].id,
            is_active=True,
        )
        db.add(teacher_user)
        db.flush()

    teacher_profile = db.query(Teacher).filter(Teacher.user_id == teacher_user.id).first()
    if not teacher_profile:
        teacher_profile = Teacher(
            user_id=teacher_user.id,
            employee_id="FAC-1001",
            phone="+91-9810001001",
            department_id=dept.id,
            designation="Associate Professor",
        )
        db.add(teacher_profile)
        db.flush()

    # 6. Starter Class & Subject (so teacher has an active class ready to use)
    classroom = db.query(ClassRoom).filter(ClassRoom.code == "CSE-5A").first()
    if not classroom:
        classroom = ClassRoom(
            name="B.Tech CSE Semester 5 - Section A",
            code="CSE-5A",
            department_id=dept.id,
            course_id=course.id,
            semester=5,
            section="A",
            academic_year="2026-2027",
            teacher_id=teacher_profile.id,
        )
        db.add(classroom)
        db.flush()

    subject = db.query(Subject).filter(Subject.code == "CS501").first()
    if not subject:
        subject = Subject(
            name="Computer Vision & Pattern Recognition",
            code="CS501",
            class_id=classroom.id,
            teacher_id=teacher_profile.id,
            credits=4,
        )
        db.add(subject)
        db.flush()

    subject2 = db.query(Subject).filter(Subject.code == "CS502").first()
    if not subject2:
        subject2 = Subject(
            name="Machine Learning Systems",
            code="CS502",
            class_id=classroom.id,
            teacher_id=teacher_profile.id,
            credits=4,
        )
        db.add(subject2)
        db.flush()

    # 7. Default Student User (no fake attendance records, no fake face embedding)
    student_user = db.query(User).filter(User.email == "student@faceattend.ai").first()
    if not student_user:
        student_user = User(
            email="student@faceattend.ai",
            full_name="Aarav Mehta",
            password_hash=hash_password("Student@123"),
            role_id=roles_by_name["STUDENT"].id,
            is_active=True,
        )
        db.add(student_user)
        db.flush()

    student_profile = db.query(Student).filter(Student.user_id == student_user.id).first()
    if not student_profile:
        student_profile = Student(
            user_id=student_user.id,
            roll_number="CSE2026001",
            full_name="Aarav Mehta",
            email="student@faceattend.ai",
            phone="+91-9820002001",
            department_id=dept.id,
            course_id=course.id,
            semester=5,
            section="A",
            biometric_consent_given=False,
            face_registered=False,
        )
        db.add(student_profile)
        db.flush()

    enrollment = (
        db.query(Enrollment)
        .filter(
            Enrollment.student_id == student_profile.id,
            Enrollment.class_id == classroom.id,
        )
        .first()
    )
    if not enrollment:
        db.add(Enrollment(student_id=student_profile.id, class_id=classroom.id, is_active=True))

    db.commit()
