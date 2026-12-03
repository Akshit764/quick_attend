from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_roles
from app.core.security import hash_password
from app.db.session import get_db
from app.models.models import (
    ClassRoom,
    Course,
    Department,
    Enrollment,
    Role,
    Student,
    Subject,
    Teacher,
    User,
)
from app.schemas.schemas import (
    ClassCreate,
    ClassOut,
    ClassUpdate,
    CourseCreate,
    CourseOut,
    DepartmentCreate,
    DepartmentOut,
    EnrollmentRequest,
    SubjectCreate,
    SubjectOut,
    SubjectUpdate,
    TeacherCreate,
    TeacherOut,
    TeacherUpdate,
)
from app.services.audit import write_audit_log


router = APIRouter(tags=["Academics"])


# ---------- Departments & Courses ----------
@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.query(Department).order_by(Department.name).all()


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    if db.query(Department).filter((Department.code == payload.code.upper()) | (Department.name == payload.name)).first():
        raise HTTPException(status_code=409, detail="Department already exists")
    dept = Department(name=payload.name.strip(), code=payload.code.upper().strip(), description=payload.description)
    db.add(dept)
    db.commit()
    db.refresh(dept)
    return dept


@router.get("/courses", response_model=list[CourseOut])
def list_courses(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.query(Course).order_by(Course.name).all()


@router.post("/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
def create_course(
    payload: CourseCreate,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    if db.query(Course).filter(Course.code == payload.code.upper()).first():
        raise HTTPException(status_code=409, detail="Course code already exists")
    course = Course(
        name=payload.name.strip(),
        code=payload.code.upper().strip(),
        department_id=payload.department_id,
        total_semesters=payload.total_semesters,
    )
    db.add(course)
    db.commit()
    db.refresh(course)
    return course


# ---------- Teachers ----------
def _teacher_to_out(t: Teacher) -> TeacherOut:
    return TeacherOut(
        id=t.id,
        user_id=t.user_id,
        full_name=t.user.full_name if t.user else "",
        email=t.user.email if t.user else "",
        employee_id=t.employee_id,
        phone=t.phone,
        department_id=t.department_id,
        department_name=t.department.name if t.department else None,
        designation=t.designation,
        is_active=t.user.is_active if t.user else True,
        created_at=t.created_at,
    )


@router.get("/teachers", response_model=list[TeacherOut])
def list_teachers(
    current_user: User = Depends(require_roles("ADMIN", "TEACHER")),
    db: Session = Depends(get_db),
):
    teachers = (
        db.query(Teacher)
        .options(joinedload(Teacher.user), joinedload(Teacher.department))
        .order_by(Teacher.created_at.desc())
        .all()
    )
    return [_teacher_to_out(t) for t in teachers]


@router.post("/teachers", response_model=TeacherOut, status_code=status.HTTP_201_CREATED)
def create_teacher(
    request: Request,
    payload: TeacherCreate,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    email_norm = payload.email.lower().strip()
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(status_code=409, detail="Email already registered")
    if db.query(Teacher).filter(Teacher.employee_id == payload.employee_id.strip()).first():
        raise HTTPException(status_code=409, detail="Employee ID already exists")

    role = db.query(Role).filter(Role.name == "TEACHER").first()
    if not role:
        raise HTTPException(status_code=500, detail="TEACHER role missing")

    user = User(
        email=email_norm,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role_id=role.id,
        is_active=True,
    )
    db.add(user)
    db.flush()

    teacher = Teacher(
        user_id=user.id,
        employee_id=payload.employee_id.strip(),
        phone=payload.phone,
        department_id=payload.department_id,
        designation=payload.designation,
    )
    db.add(teacher)
    db.flush()

    write_audit_log(
        db,
        actor=current_user,
        action="TEACHER_CREATED",
        resource_type="teacher",
        resource_id=teacher.id,
        after_state={"email": email_norm, "employee_id": teacher.employee_id},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(teacher)
    return _teacher_to_out(teacher)


@router.put("/teachers/{teacher_id}", response_model=TeacherOut)
def update_teacher(
    teacher_id: int,
    payload: TeacherUpdate,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    teacher = (
        db.query(Teacher)
        .options(joinedload(Teacher.user), joinedload(Teacher.department))
        .filter(Teacher.id == teacher_id)
        .first()
    )
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")

    if payload.full_name is not None and teacher.user:
        teacher.user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        teacher.phone = payload.phone
    if payload.department_id is not None:
        teacher.department_id = payload.department_id
    if payload.designation is not None:
        teacher.designation = payload.designation
    if payload.is_active is not None and teacher.user:
        teacher.user.is_active = payload.is_active

    db.commit()
    db.refresh(teacher)
    return _teacher_to_out(teacher)


@router.delete("/teachers/{teacher_id}")
def delete_teacher(
    teacher_id: int,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    teacher = db.query(Teacher).filter(Teacher.id == teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")
    user = db.query(User).filter(User.id == teacher.user_id).first()
    if user:
        db.delete(user)
    else:
        db.delete(teacher)
    db.commit()
    return {"message": "Teacher deleted successfully"}


# ---------- Classes ----------
def _class_to_out(c: ClassRoom) -> ClassOut:
    active_students = sum(1 for e in (c.enrollments or []) if e.is_active)
    return ClassOut(
        id=c.id,
        name=c.name,
        code=c.code,
        department_id=c.department_id,
        department_name=c.department.name if c.department else None,
        course_id=c.course_id,
        course_name=c.course.name if c.course else None,
        semester=c.semester,
        section=c.section,
        academic_year=c.academic_year,
        teacher_id=c.teacher_id,
        teacher_name=c.teacher.user.full_name if c.teacher and c.teacher.user else None,
        student_count=active_students,
        subject_count=len(c.subjects or []),
        created_at=c.created_at,
    )


@router.get("/classes", response_model=list[ClassOut])
def list_classes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(ClassRoom).options(
        joinedload(ClassRoom.department),
        joinedload(ClassRoom.course),
        joinedload(ClassRoom.teacher).joinedload(Teacher.user),
        joinedload(ClassRoom.enrollments),
        joinedload(ClassRoom.subjects),
    )

    role_name = current_user.role.name.upper()
    if role_name == "TEACHER" and current_user.teacher_profile:
        tid = current_user.teacher_profile.id
        sub_class_ids = [s.class_id for s in db.query(Subject).filter(Subject.teacher_id == tid).all()]
        q = q.filter((ClassRoom.teacher_id == tid) | (ClassRoom.id.in_(sub_class_ids)))
    elif role_name == "STUDENT" and current_user.student_profile:
        sid = current_user.student_profile.id
        enrolled_cids = [
            e.class_id
            for e in db.query(Enrollment).filter(Enrollment.student_id == sid, Enrollment.is_active.is_(True)).all()
        ]
        if not enrolled_cids:
            return []
        q = q.filter(ClassRoom.id.in_(enrolled_cids))

    classes = q.order_by(ClassRoom.name).all()
    return [_class_to_out(c) for c in classes]


@router.post("/classes", response_model=ClassOut, status_code=status.HTTP_201_CREATED)
def create_class(
    request: Request,
    payload: ClassCreate,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    code_norm = payload.code.upper().strip()
    if db.query(ClassRoom).filter(ClassRoom.code == code_norm).first():
        raise HTTPException(status_code=409, detail="Class code already exists")

    cls = ClassRoom(
        name=payload.name.strip(),
        code=code_norm,
        department_id=payload.department_id,
        course_id=payload.course_id,
        semester=payload.semester,
        section=payload.section.strip(),
        academic_year=payload.academic_year.strip(),
        teacher_id=payload.teacher_id,
    )
    db.add(cls)
    db.flush()

    write_audit_log(
        db,
        actor=current_user,
        action="CLASS_CREATED",
        resource_type="class",
        resource_id=cls.id,
        after_state={"code": cls.code, "name": cls.name},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(cls)
    return _class_to_out(cls)


@router.put("/classes/{class_id}", response_model=ClassOut)
def update_class(
    class_id: int,
    payload: ClassUpdate,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    cls = db.query(ClassRoom).filter(ClassRoom.id == class_id).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Class not found")

    if payload.name is not None:
        cls.name = payload.name.strip()
    if payload.code is not None:
        code_norm = payload.code.upper().strip()
        dup = db.query(ClassRoom).filter(ClassRoom.code == code_norm, ClassRoom.id != class_id).first()
        if dup:
            raise HTTPException(status_code=409, detail="Class code already exists")
        cls.code = code_norm
    if payload.department_id is not None:
        cls.department_id = payload.department_id
    if payload.course_id is not None:
        cls.course_id = payload.course_id
    if payload.semester is not None:
        cls.semester = payload.semester
    if payload.section is not None:
        cls.section = payload.section.strip()
    if payload.academic_year is not None:
        cls.academic_year = payload.academic_year.strip()
    if payload.teacher_id is not None:
        cls.teacher_id = payload.teacher_id

    db.commit()
    db.refresh(cls)
    return _class_to_out(cls)


@router.delete("/classes/{class_id}")
def delete_class(
    class_id: int,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    cls = db.query(ClassRoom).filter(ClassRoom.id == class_id).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Class not found")
    db.delete(cls)
    db.commit()
    return {"message": "Class deleted successfully"}


# ---------- Enrollments ----------
@router.post("/enrollments")
def enroll_students(
    request: Request,
    payload: EnrollmentRequest,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    cls = db.query(ClassRoom).filter(ClassRoom.id == payload.class_id).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Class not found")

    added = 0
    for sid in set(payload.student_ids):
        student = db.query(Student).filter(Student.id == sid).first()
        if not student:
            continue
        existing = (
            db.query(Enrollment)
            .filter(Enrollment.student_id == sid, Enrollment.class_id == payload.class_id)
            .first()
        )
        if existing:
            if not existing.is_active:
                existing.is_active = True
                added += 1
        else:
            db.add(Enrollment(student_id=sid, class_id=payload.class_id, is_active=True))
            added += 1

    write_audit_log(
        db,
        actor=current_user,
        action="STUDENTS_ENROLLED",
        resource_type="class",
        resource_id=payload.class_id,
        after_state={"student_ids": payload.student_ids, "added": added},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"message": f"Enrolled {added} student(s) into {cls.name}", "added": added}


@router.delete("/enrollments/{class_id}/{student_id}")
def unenroll_student(
    class_id: int,
    student_id: int,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    enrollment = (
        db.query(Enrollment)
        .filter(Enrollment.class_id == class_id, Enrollment.student_id == student_id)
        .first()
    )
    if not enrollment:
        raise HTTPException(status_code=404, detail="Enrollment not found")
    db.delete(enrollment)
    db.commit()
    return {"message": "Student removed from class"}


# ---------- Subjects ----------
def _subject_to_out(s: Subject) -> SubjectOut:
    return SubjectOut(
        id=s.id,
        name=s.name,
        code=s.code,
        class_id=s.class_id,
        class_name=s.classroom.name if s.classroom else None,
        teacher_id=s.teacher_id,
        teacher_name=s.teacher.user.full_name if s.teacher and s.teacher.user else None,
        credits=s.credits,
        created_at=s.created_at,
    )


@router.get("/subjects", response_model=list[SubjectOut])
def list_subjects(
    class_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Subject).options(
        joinedload(Subject.classroom),
        joinedload(Subject.teacher).joinedload(Teacher.user),
    )
    if class_id:
        q = q.filter(Subject.class_id == class_id)
    role_name = current_user.role.name.upper()
    if role_name == "TEACHER" and current_user.teacher_profile:
        tid = current_user.teacher_profile.id
        q = q.join(Subject.classroom).filter((Subject.teacher_id == tid) | (ClassRoom.teacher_id == tid))
    elif role_name == "STUDENT" and current_user.student_profile:
        sid = current_user.student_profile.id
        cids = [
            e.class_id
            for e in db.query(Enrollment).filter(Enrollment.student_id == sid, Enrollment.is_active.is_(True)).all()
        ]
        if not cids:
            return []
        q = q.filter(Subject.class_id.in_(cids))

    return [_subject_to_out(s) for s in q.order_by(Subject.name).all()]


@router.post("/subjects", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
def create_subject(
    payload: SubjectCreate,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    code_norm = payload.code.upper().strip()
    if db.query(Subject).filter(Subject.code == code_norm).first():
        raise HTTPException(status_code=409, detail="Subject code already exists")
    if not db.query(ClassRoom).filter(ClassRoom.id == payload.class_id).first():
        raise HTTPException(status_code=404, detail="Target class not found")

    subj = Subject(
        name=payload.name.strip(),
        code=code_norm,
        class_id=payload.class_id,
        teacher_id=payload.teacher_id,
        credits=payload.credits,
    )
    db.add(subj)
    db.commit()
    db.refresh(subj)
    return _subject_to_out(subj)


@router.put("/subjects/{subject_id}", response_model=SubjectOut)
def update_subject(
    subject_id: int,
    payload: SubjectUpdate,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    subj = db.query(Subject).filter(Subject.id == subject_id).first()
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")
    if payload.name is not None:
        subj.name = payload.name.strip()
    if payload.code is not None:
        subj.code = payload.code.upper().strip()
    if payload.class_id is not None:
        subj.class_id = payload.class_id
    if payload.teacher_id is not None:
        subj.teacher_id = payload.teacher_id
    if payload.credits is not None:
        subj.credits = payload.credits
    db.commit()
    db.refresh(subj)
    return _subject_to_out(subj)


@router.delete("/subjects/{subject_id}")
def delete_subject(
    subject_id: int,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    subj = db.query(Subject).filter(Subject.id == subject_id).first()
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")
    db.delete(subj)
    db.commit()
    return {"message": "Subject deleted successfully"}
