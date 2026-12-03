from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Bridge Streamlit Cloud secrets into env before loading app settings
try:
    for _k in ("DATABASE_URL", "SECRET_KEY", "JWT_SECRET_KEY", "BIOMETRIC_ENCRYPTION_KEY"):
        if _k in st.secrets and not os.environ.get(_k):
            os.environ[_k] = str(st.secrets[_k])
except Exception:
    pass

from app.core.config import get_settings  # noqa: E402
from app.core.security import decrypt_embedding, encrypt_embedding, hash_password, verify_password  # noqa: E402
from app.db.seed import seed_initial_data  # noqa: E402
from app.db.session import Base, SessionLocal, engine  # noqa: E402
from app.ml.face_engine import get_face_engine  # noqa: E402
from app.models.models import (  # noqa: E402
    AttendanceRecord,
    AttendanceSession,
    AuditLog,
    ClassRoom,
    Course,
    Department,
    Enrollment,
    FaceEmbedding,
    Role,
    Student,
    Subject,
    SystemSetting,
    Teacher,
    User,
)
from app.services.audit import write_audit_log  # noqa: E402
from app.services.reports_service import (  # noqa: E402
    build_report_data,
    export_report_csv,
    export_report_pdf,
    export_report_xlsx,
)
from app.services.settings_service import get_runtime_biometric_config  # noqa: E402


ICON_PATH = ROOT_DIR / "frontend" / "public" / "icon-192.png"

st.set_page_config(
    page_title="QuickAttend — Smart Face Recognition Attendance",
    page_icon=str(ICON_PATH) if ICON_PATH.exists() else "🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom QuickAttend SaaS styling (dark navy sidebar + blue/purple accents)
st.markdown(
    """
    <style>
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0b1324 0%, #13203d 100%);
    }
    [data-testid="stSidebar"] * {
        color: #e2e8f0;
    }
    [data-testid="stSidebar"] .stSelectbox label,
    [data-testid="stSidebar"] .stRadio label {
        color: #cbd5e1 !important;
    }
    .qa-banner {
        background: linear-gradient(90deg, #0f172a 0%, #1d4ed8 55%, #7c3aed 100%);
        color: white;
        padding: 1.25rem 1.5rem;
        border-radius: 16px;
        margin-bottom: 1.25rem;
    }
    .qa-card {
        background: white;
        border: 1px solid #e2e8f0;
        border-radius: 14px;
        padding: 1rem 1.25rem;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def init_app_resources():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    return get_face_engine()


face_engine = init_app_resources()
settings = get_settings()


def get_session_user(db) -> User | None:
    uid = st.session_state.get("user_id")
    if not uid:
        return None
    return db.query(User).filter(User.id == uid, User.is_active.is_(True)).first()


def render_login():
    col_left, col_mid, col_right = st.columns([1, 1.4, 1])
    with col_mid:
        if ICON_PATH.exists():
            c1, c2, c3 = st.columns([1.4, 1, 1.4])
            with c2:
                st.image(str(ICON_PATH), width=76)
        st.markdown(
            "<h1 style='text-align:center;margin-bottom:0;'>QuickAttend</h1>"
            "<p style='text-align:center;color:#64748b;margin-top:4px;'>Smart Face Recognition Attendance System</p>",
            unsafe_allow_html=True,
        )

        tab_login, tab_signup = st.tabs(["Sign In", "Student Sign Up"])

        with tab_login:
            with st.form("login_form"):
                email = st.text_input("Email Address", value=st.session_state.get("prefill_email", ""))
                password = st.text_input("Password", type="password", value=st.session_state.get("prefill_pass", ""))
                submitted = st.form_submit_button("Sign In to QuickAttend", type="primary", use_container_width=True)

            if submitted:
                db = SessionLocal()
                try:
                    user = db.query(User).filter(User.email == email.strip().lower()).first()
                    if not user or not verify_password(password, user.password_hash):
                        st.error("Invalid email or password.")
                    elif not user.is_active:
                        st.error("This account is disabled.")
                    else:
                        user.last_login_at = datetime.now(timezone.utc)
                        write_audit_log(db, actor=user, action="LOGIN_SUCCESS_STREAMLIT", resource_type="user", resource_id=user.id)
                        db.commit()
                        st.session_state["user_id"] = user.id
                        st.session_state["user_role"] = user.role.name
                        st.session_state["user_name"] = user.full_name
                        st.rerun()
                finally:
                    db.close()

            st.caption("Starter Accounts (Click to Autofill):")
            b1, b2, b3 = st.columns(3)
            if b1.button("Admin", use_container_width=True):
                st.session_state["prefill_email"] = "admin@faceattend.ai"
                st.session_state["prefill_pass"] = "Admin@123"
                st.rerun()
            if b2.button("Teacher", use_container_width=True):
                st.session_state["prefill_email"] = "teacher@faceattend.ai"
                st.session_state["prefill_pass"] = "Teacher@123"
                st.rerun()
            if b3.button("Student", use_container_width=True):
                st.session_state["prefill_email"] = "student@faceattend.ai"
                st.session_state["prefill_pass"] = "Student@123"
                st.rerun()

        with tab_signup:
            with st.form("student_signup_form"):
                s_name = st.text_input("Full Name")
                s_roll = st.text_input("Roll Number / Student ID")
                s_email = st.text_input("Email")
                s_phone = st.text_input("Phone")
                c1, c2 = st.columns(2)
                s_sem = c1.number_input("Semester", min_value=1, max_value=12, value=1)
                s_sec = c2.text_input("Section", value="A")
                s_pass = st.text_input("Password (min 6 chars)", type="password")
                do_reg = st.form_submit_button("Create Student Account", type="primary", use_container_width=True)

            if do_reg:
                if len(s_pass) < 6 or not s_name or not s_roll or not s_email:
                    st.error("Please fill all required fields (password min 6 characters).")
                else:
                    db = SessionLocal()
                    try:
                        email_norm = s_email.strip().lower()
                        if db.query(User).filter(User.email == email_norm).first():
                            st.error("Email already registered.")
                        elif db.query(Student).filter(Student.roll_number == s_roll.strip()).first():
                            st.error("Roll number already exists.")
                        else:
                            role = db.query(Role).filter(Role.name == "STUDENT").first()
                            u = User(
                                email=email_norm,
                                full_name=s_name.strip(),
                                password_hash=hash_password(s_pass),
                                role_id=role.id,
                                is_active=True,
                            )
                            db.add(u)
                            db.flush()
                            st_rec = Student(
                                user_id=u.id,
                                roll_number=s_roll.strip(),
                                full_name=s_name.strip(),
                                email=email_norm,
                                phone=s_phone or None,
                                semester=int(s_sem),
                                section=s_sec.strip() or "A",
                            )
                            db.add(st_rec)
                            db.commit()
                            st.session_state["user_id"] = u.id
                            st.session_state["user_role"] = "STUDENT"
                            st.session_state["user_name"] = u.full_name
                            st.rerun()
                    finally:
                        db.close()


def render_dashboard(db, user: User, role: str):
    st.markdown(
        f"<div class='qa-banner'><h2 style='margin:0;'>Welcome to QuickAttend, {user.full_name}</h2>"
        f"<p style='margin:4px 0 0;opacity:0.9;'>Role: {role} • Live Database Analytics</p></div>",
        unsafe_allow_html=True,
    )

    if role == "STUDENT":
        student = user.student_profile
        if not student:
            st.warning("Student profile not linked.")
            return
        report = build_report_data(db, student_id=student.id)
        s = report["summary"]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Overall Attendance %", f"{s['attendance_percentage']}%")
        c2.metric("Present + Late", s["present"] + s["late"])
        c3.metric("Absent", s["absent"])
        c4.metric("Biometric Face", "Registered" if student.face_registered else "Pending")

        st.subheader("Enrolled Classes")
        enrs = db.query(Enrollment).filter(Enrollment.student_id == student.id, Enrollment.is_active.is_(True)).all()
        if enrs:
            st.dataframe(
                pd.DataFrame([
                    {
                        "Code": e.classroom.code,
                        "Class": e.classroom.name,
                        "Semester": e.classroom.semester,
                        "Section": e.classroom.section,
                    }
                    for e in enrs if e.classroom
                ]),
                use_container_width=True,
                hide_index=True,
            )

        st.subheader("Attendance History")
        if report["records"]:
            st.dataframe(pd.DataFrame(report["records"]), use_container_width=True, hide_index=True)
        else:
            st.info("No attendance records recorded yet.")
        return

    # Admin / Teacher Dashboard
    today = date.today()
    total_students = db.query(Student).count()
    total_teachers = db.query(Teacher).count()
    total_classes = db.query(ClassRoom).count()
    today_recs = db.query(AttendanceRecord).filter(AttendanceRecord.attendance_date == today).all()
    present_today = sum(1 for r in today_recs if r.status in {"Present", "Late"})
    absent_today = sum(1 for r in today_recs if r.status == "Absent")

    report = build_report_data(db, start_date=today - timedelta(days=30), end_date=today)
    pct = report["summary"]["attendance_percentage"] if not today_recs else round((present_today / len(today_recs)) * 100, 2)

    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("Total Students", total_students)
    m2.metric("Total Teachers", total_teachers)
    m3.metric("Total Classes", total_classes)
    m4.metric("Present Today", present_today)
    m5.metric("Absent Today", absent_today)
    m6.metric("Attendance %", f"{pct}%")

    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("Daily Attendance Trend")
        if report["daily"]:
            df_daily = pd.DataFrame(report["daily"]).set_index("date")[["present", "absent"]]
            st.line_chart(df_daily)
        else:
            st.info("No daily attendance data yet.")
    with col_b:
        st.subheader("Class-wise Attendance %")
        if report["class_wise"]:
            df_cls = pd.DataFrame(report["class_wise"]).set_index("class_code")[["attendance_percentage"]]
            st.bar_chart(df_cls)
        else:
            st.info("Start an attendance session to view class comparisons.")

    st.subheader("Latest Attendance Records")
    if report["records"]:
        st.dataframe(pd.DataFrame(report["records"][:12]), use_container_width=True, hide_index=True)
    else:
        st.info("No attendance records yet. Go to Live Attendance to begin.")


def render_students(db, actor: User, role: str):
    st.header("Student Registration & Directory")
    depts = db.query(Department).order_by(Department.name).all()
    courses = db.query(Course).order_by(Course.name).all()
    classes = db.query(ClassRoom).order_by(ClassRoom.name).all()

    if role == "ADMIN":
        with st.expander("➕ Register New Student", expanded=False):
            with st.form("create_student_st"):
                c1, c2 = st.columns(2)
                full_name = c1.text_input("Full Name *")
                roll_no = c2.text_input("Roll Number / Student ID *")
                email = c1.text_input("Email *")
                phone = c2.text_input("Phone")
                dept_map = {d.name: d.id for d in depts}
                course_map = {c.name: c.id for c in courses}
                dept_sel = c1.selectbox("Department", list(dept_map.keys()) if dept_map else ["None"])
                course_sel = c2.selectbox("Course", list(course_map.keys()) if course_map else ["None"])
                sem = c1.number_input("Semester", min_value=1, max_value=12, value=1)
                sec = c2.text_input("Section", value="A")
                cls_map = {f"{c.code} — {c.name}": c.id for c in classes}
                cls_sel = st.multiselect("Enroll in Classes", list(cls_map.keys()), default=list(cls_map.keys())[:1])
                consent = st.checkbox("Informed biometric consent granted")
                pw = st.text_input("Portal Password", value="Student@123", type="password")
                ok = st.form_submit_button("Register Student", type="primary")

            if ok:
                if not full_name or not roll_no or not email:
                    st.error("Full Name, Roll Number, and Email are required.")
                elif db.query(User).filter(User.email == email.strip().lower()).first():
                    st.error("Email already exists.")
                elif db.query(Student).filter(Student.roll_number == roll_no.strip()).first():
                    st.error("Roll Number already exists.")
                else:
                    s_role = db.query(Role).filter(Role.name == "STUDENT").first()
                    u = User(
                        email=email.strip().lower(),
                        full_name=full_name.strip(),
                        password_hash=hash_password(pw or "Student@123"),
                        role_id=s_role.id,
                        is_active=True,
                    )
                    db.add(u)
                    db.flush()
                    st_obj = Student(
                        user_id=u.id,
                        roll_number=roll_no.strip(),
                        full_name=full_name.strip(),
                        email=email.strip().lower(),
                        phone=phone or None,
                        department_id=dept_map.get(dept_sel),
                        course_id=course_map.get(course_sel),
                        semester=int(sem),
                        section=sec.strip() or "A",
                        biometric_consent_given=consent,
                        biometric_consent_at=datetime.now(timezone.utc) if consent else None,
                    )
                    db.add(st_obj)
                    db.flush()
                    for lbl in cls_sel:
                        db.add(Enrollment(student_id=st_obj.id, class_id=cls_map[lbl], is_active=True))
                    write_audit_log(db, actor=actor, action="STUDENT_CREATED", resource_type="student", resource_id=st_obj.id)
                    db.commit()
                    st.success(f"Registered student {st_obj.full_name} ({st_obj.roll_number}).")
                    st.rerun()

    students = db.query(Student).order_by(Student.created_at.desc()).all()
    if students:
        st.dataframe(
            pd.DataFrame([
                {
                    "ID": s.id,
                    "Roll Number": s.roll_number,
                    "Full Name": s.full_name,
                    "Email": s.email,
                    "Semester": s.semester,
                    "Section": s.section,
                    "Face Registered": "Yes" if s.face_registered else "Pending",
                    "Consent": "Yes" if s.biometric_consent_given else "No",
                }
                for s in students
            ]),
            use_container_width=True,
            hide_index=True,
        )


def render_face_registration(db, actor: User):
    st.header("Biometric Face Registration")
    students = db.query(Student).order_by(Student.full_name).all()
    if not students:
        st.info("Register a student first.")
        return

    s_map = {f"{s.roll_number} — {s.full_name} ({'Enrolled' if s.face_registered else 'Pending'})": s for s in students}
    selected_label = st.selectbox("Select Student", list(s_map.keys()))
    student = s_map[selected_label]

    cfg = get_runtime_biometric_config(db)
    consent = st.checkbox(
        "Informed Biometric Consent: Student consents to encrypted 128-D face embedding storage.",
        value=student.biometric_consent_given,
    )
    re_enroll = st.checkbox("Authorized Re-enrollment (replace existing embeddings)", value=student.face_registered)

    col1, col2 = st.columns(2)
    with col1:
        cam_img = st.camera_input("Capture Face via Webcam")
    with col2:
        uploaded_files = st.file_uploader(
            "Or Upload Face Images (JPG/PNG)", type=["jpg", "jpeg", "png"], accept_multiple_files=True
        )

    raw_images: list[tuple[str, bytes]] = []
    if cam_img is not None:
        raw_images.append(("front", cam_img.getvalue()))
    if uploaded_files:
        for idx, uf in enumerate(uploaded_files):
            raw_images.append((f"upload_{idx + 1}", uf.getvalue()))

    if st.button("Enroll Face Embeddings", type="primary", disabled=not raw_images):
        if not consent:
            st.error("Informed biometric consent is required before enrollment.")
            return
        existing = db.query(FaceEmbedding).filter(FaceEmbedding.student_id == student.id, FaceEmbedding.is_active.is_(True)).all()
        if existing and not re_enroll:
            st.error("Student already has registered embeddings. Check Authorized Re-enrollment to replace them.")
            return

        stored = 0
        qualities = []
        now = datetime.now(timezone.utc)
        expires = now + timedelta(days=cfg["biometric_retention_days"])
        for label, img_bytes in raw_images:
            try:
                analysis = face_engine.analyze_image(img_bytes, num_jitters=1)
            except ValueError as exc:
                st.error(f"{label}: {exc}")
                return
            if analysis.face_count != 1:
                st.error(f"{label}: Expected exactly 1 face, found {analysis.face_count}.")
                return
            face = analysis.faces[0]
            if face.quality_score < cfg["face_min_quality_score"]:
                st.error(f"{label}: Quality too low ({face.quality_score:.2f}). {'; '.join(face.issues)}")
                return
            enc_blob, emb_hash = encrypt_embedding(face.embedding)
            db.add(
                FaceEmbedding(
                    student_id=student.id,
                    encrypted_embedding=enc_blob,
                    embedding_hash=emb_hash,
                    model_name=face_engine.model_name,
                    quality_score=face.quality_score,
                    angle_label=label,
                    consent_version="v1.0",
                    retention_expires_at=expires,
                    is_active=True,
                )
            )
            stored += 1
            qualities.append(face.quality_score)

        if existing and re_enroll:
            for old in existing:
                old.is_active = False

        student.biometric_consent_given = True
        student.biometric_consent_at = now
        student.face_registered = True
        write_audit_log(db, actor=actor, action="FACE_REGISTERED_STREAMLIT", resource_type="student", resource_id=student.id)
        db.commit()
        st.success(f"Enrolled {stored} encrypted embedding(s) for {student.full_name} (avg quality {np.mean(qualities):.0%}).")

    if actor.role.name.upper() == "ADMIN" and student.face_registered:
        if st.button("Delete Biometric Data for Selected Student"):
            db.query(FaceEmbedding).filter(FaceEmbedding.student_id == student.id).delete()
            student.face_registered = False
            write_audit_log(db, actor=actor, action="BIOMETRIC_DATA_DELETED", resource_type="student", resource_id=student.id)
            db.commit()
            st.warning(f"Deleted biometric embeddings for {student.full_name}.")
            st.rerun()


def render_academics(db, actor: User, role: str):
    st.header("Teachers, Classes & Subjects")
    t1, t2, t3 = st.tabs(["Classes & Enrollments", "Subjects", "Teachers"])

    with t1:
        classes = db.query(ClassRoom).order_by(ClassRoom.name).all()
        if role == "ADMIN":
            with st.form("add_cls_st"):
                c1, c2, c3, c4 = st.columns(4)
                cname = c1.text_input("Class Name")
                ccode = c2.text_input("Code (e.g. CSE-6A)")
                csem = c3.number_input("Sem", min_value=1, max_value=12, value=5)
                csec = c4.text_input("Section", value="A")
                if st.form_submit_button("Create Class") and cname and ccode:
                    if not db.query(ClassRoom).filter(ClassRoom.code == ccode.upper().strip()).first():
                        db.add(ClassRoom(name=cname.strip(), code=ccode.upper().strip(), semester=int(csem), section=csec.strip()))
                        db.commit()
                        st.success("Class created.")
                        st.rerun()
        st.dataframe(
            pd.DataFrame([
                {"Code": c.code, "Name": c.name, "Semester": c.semester, "Section": c.section, "Students": sum(1 for e in c.enrollments if e.is_active)}
                for c in classes
            ]),
            use_container_width=True,
            hide_index=True,
        )

    with t2:
        classes = db.query(ClassRoom).order_by(ClassRoom.name).all()
        subjects = db.query(Subject).order_by(Subject.name).all()
        if role == "ADMIN" and classes:
            cmap = {f"{c.code} — {c.name}": c.id for c in classes}
            with st.form("add_sub_st"):
                c1, c2, c3 = st.columns(3)
                sname = c1.text_input("Subject Name")
                scode = c2.text_input("Code")
                scls = c3.selectbox("Class", list(cmap.keys()))
                if st.form_submit_button("Add Subject") and sname and scode:
                    if not db.query(Subject).filter(Subject.code == scode.upper().strip()).first():
                        db.add(Subject(name=sname.strip(), code=scode.upper().strip(), class_id=cmap[scls]))
                        db.commit()
                        st.success("Subject created.")
                        st.rerun()
        st.dataframe(
            pd.DataFrame([
                {"Code": s.code, "Name": s.name, "Class": s.classroom.name if s.classroom else "", "Credits": s.credits}
                for s in subjects
            ]),
            use_container_width=True,
            hide_index=True,
        )

    with t3:
        teachers = db.query(Teacher).all()
        st.dataframe(
            pd.DataFrame([
                {"Employee ID": t.employee_id, "Name": t.user.full_name if t.user else "", "Email": t.user.email if t.user else "", "Designation": t.designation}
                for t in teachers
            ]),
            use_container_width=True,
            hide_index=True,
        )


def render_live_attendance(db, actor: User):
    st.header("Live Face Recognition Attendance")
    classes = db.query(ClassRoom).order_by(ClassRoom.name).all()
    if not classes:
        st.warning("No classes available.")
        return

    c1, c2, c3 = st.columns(3)
    cmap = {f"{c.code} — {c.name}": c for c in classes}
    cls_obj = cmap[c1.selectbox("Class", list(cmap.keys()))]
    subjects = db.query(Subject).filter(Subject.class_id == cls_obj.id).all()
    if not subjects:
        st.warning("No subjects configured for this class.")
        return
    smap = {f"{s.code} — {s.name}": s for s in subjects}
    subj_obj = smap[c2.selectbox("Subject", list(smap.keys()))]
    sess_name = c3.text_input("Session Label", value=f"{subj_obj.code} Lecture - {date.today().isoformat()}")

    active_id = st.session_state.get("active_session_id")
    active_sess = db.query(AttendanceSession).filter(AttendanceSession.id == active_id, AttendanceSession.status == "ACTIVE").first() if active_id else None

    b1, b2 = st.columns(2)
    if b1.button("START ATTENDANCE", type="primary", disabled=bool(active_sess)):
        cfg = get_runtime_biometric_config(db)
        sess = AttendanceSession(
            class_id=cls_obj.id,
            subject_id=subj_obj.id,
            teacher_id=actor.teacher_profile.id if actor.teacher_profile else cls_obj.teacher_id,
            session_name=sess_name,
            session_date=date.today(),
            start_time=datetime.now(timezone.utc),
            status="ACTIVE",
            similarity_threshold=cfg["face_similarity_threshold"],
            liveness_required=cfg["liveness_required"],
        )
        db.add(sess)
        db.commit()
        st.session_state["active_session_id"] = sess.id
        st.rerun()

    if active_sess and b2.button("End Session (Mark Remaining Absent)"):
        enrolled = db.query(Enrollment).filter(Enrollment.class_id == active_sess.class_id, Enrollment.is_active.is_(True)).all()
        existing = {r.student_id for r in db.query(AttendanceRecord).filter(AttendanceRecord.session_id == active_sess.id).all()}
        now = datetime.now(timezone.utc)
        for enr in enrolled:
            if enr.student_id not in existing:
                db.add(
                    AttendanceRecord(
                        student_id=enr.student_id,
                        class_id=active_sess.class_id,
                        subject_id=active_sess.subject_id,
                        session_id=active_sess.id,
                        attendance_date=active_sess.session_date,
                        attendance_time=now,
                        status="Absent",
                        recognition_method="MANUAL_TEACHER",
                        verification_status="VERIFIED",
                        marked_by_user_id=actor.id,
                        notes="Auto-marked absent when session ended",
                    )
                )
        active_sess.status = "COMPLETED"
        active_sess.end_time = now
        db.commit()
        st.session_state.pop("active_session_id", None)
        st.success("Session completed.")
        st.rerun()

    if not active_sess:
        st.info("Select Class and Subject, then click **START ATTENDANCE** to activate webcam recognition.")
        return

    present_cnt = db.query(AttendanceRecord).filter(AttendanceRecord.session_id == active_sess.id, AttendanceRecord.status.in_(["Present", "Late"])).count()
    enrolled_ids = {e.student_id for e in db.query(Enrollment).filter(Enrollment.class_id == active_sess.class_id, Enrollment.is_active.is_(True)).all()}
    st.success(f"Active Session: **{active_sess.session_name}** | Present: **{present_cnt} / {len(enrolled_ids)}**")

    left, right = st.columns([1.4, 1])
    with left:
        frame_file = st.camera_input("Live Attendance Camera")
        if frame_file is not None:
            img_bytes = frame_file.getvalue()
            cfg = get_runtime_biometric_config(db)
            analysis = face_engine.analyze_image(img_bytes, num_jitters=1)
            bgr = face_engine.decode_image(img_bytes)

            if analysis.face_count == 0:
                st.warning("No face detected in captured frame.")
            else:
                liveness = face_engine.check_liveness([img_bytes], min_score=cfg["liveness_min_score"])
                embs = db.query(FaceEmbedding).filter(FaceEmbedding.is_active.is_(True)).all()
                by_stu: dict[int, tuple[Student, list]] = {}
                for row in embs:
                    if row.student:
                        vec = decrypt_embedding(row.encrypted_embedding, row.embedding_hash)
                        by_stu.setdefault(row.student_id, (row.student, []))[1].append(vec)

                for face in analysis.faces:
                    best_stu, best_conf = None, 0.0
                    for stu, vecs in by_stu.values():
                        for v in vecs:
                            conf, _ = face_engine.compute_similarity(face.embedding, v)
                            if conf > best_conf:
                                best_conf = conf
                                best_stu = stu

                    top, right_x, bottom, left_x = face.box
                    color = (0, 0, 255)
                    label = "UNKNOWN"

                    if best_stu and best_conf >= active_sess.similarity_threshold:
                        if best_stu.id not in enrolled_ids:
                            st.warning(f"{best_stu.full_name} is not enrolled in this class.")
                            label = "NOT ENROLLED"
                        elif active_sess.liveness_required and not liveness.is_live:
                            st.error(f"Liveness check failed ({liveness.liveness_score:.0%}): {liveness.reason}")
                            label = "LIVENESS FAILED"
                            color = (0, 165, 255)
                        else:
                            dup = db.query(AttendanceRecord).filter(
                                AttendanceRecord.student_id == best_stu.id,
                                AttendanceRecord.session_id == active_sess.id,
                            ).first()
                            if dup:
                                st.info(f"Duplicate warning: {best_stu.full_name} ({best_stu.roll_number}) already marked {dup.status}.")
                                label = f"DUPLICATE: {best_stu.roll_number}"
                                color = (255, 165, 0)
                            else:
                                now = datetime.now(timezone.utc)
                                start_t = active_sess.start_time.replace(tzinfo=timezone.utc) if active_sess.start_time.tzinfo is None else active_sess.start_time
                                status_val = "Late" if (now - start_t).total_seconds() / 60 > cfg["attendance_late_grace_minutes"] else "Present"
                                db.add(
                                    AttendanceRecord(
                                        student_id=best_stu.id,
                                        class_id=active_sess.class_id,
                                        subject_id=active_sess.subject_id,
                                        session_id=active_sess.id,
                                        attendance_date=active_sess.session_date,
                                        attendance_time=now,
                                        status=status_val,
                                        recognition_method="FACE_AI",
                                        verification_status="LIVENESS_PASSED",
                                        confidence_score=best_conf,
                                        liveness_score=liveness.liveness_score,
                                        marked_by_user_id=actor.id,
                                    )
                                )
                                db.commit()
                                st.success(f"Marked **{status_val}** for **{best_stu.full_name}** ({best_stu.roll_number}) — Confidence {best_conf:.0%}")
                                label = f"{best_stu.full_name} ({best_conf:.0%})"
                                color = (16, 185, 129)
                    else:
                        st.error(f"Unknown / low-confidence face rejected ({best_conf:.0%}).")

                    cv2.rectangle(bgr, (left_x, top), (right_x, bottom), color, 3)
                    cv2.putText(bgr, label, (left_x, max(20, top - 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

                st.image(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), caption="Processed Frame", use_container_width=True)

    with right:
        st.subheader("Teacher Fallback Verification")
        enrolled_students = db.query(Student).join(Student.enrollments).filter(Enrollment.class_id == active_sess.class_id, Enrollment.is_active.is_(True)).all()
        if enrolled_students:
            with st.form("manual_fallback_st"):
                st_map = {f"{s.roll_number} — {s.full_name}": s.id for s in enrolled_students}
                sel_st = st.selectbox("Student", list(st_map.keys()))
                sel_status = st.selectbox("Status", ["Present", "Late", "Excused"])
                sel_reason = st.text_input("Reason", value="Teacher manual verification")
                if st.form_submit_button("Mark Manually"):
                    sid = st_map[sel_st]
                    if db.query(AttendanceRecord).filter(AttendanceRecord.student_id == sid, AttendanceRecord.session_id == active_sess.id).first():
                        st.warning("Attendance already marked for this student in the session.")
                    else:
                        db.add(
                            AttendanceRecord(
                                student_id=sid,
                                class_id=active_sess.class_id,
                                subject_id=active_sess.subject_id,
                                session_id=active_sess.id,
                                attendance_date=active_sess.session_date,
                                attendance_time=datetime.now(timezone.utc),
                                status=sel_status,
                                recognition_method="MANUAL_TEACHER",
                                verification_status="TEACHER_OVERRIDE",
                                marked_by_user_id=actor.id,
                                notes=sel_reason,
                            )
                        )
                        write_audit_log(db, actor=actor, action="ATTENDANCE_MARKED_MANUAL", resource_type="attendance_session", resource_id=active_sess.id, reason=sel_reason)
                        db.commit()
                        st.success("Marked manually with audit log.")
                        st.rerun()


def render_reports_and_records(db, actor: User, role: str):
    st.header("Attendance Records, Reports & Exports")
    report = build_report_data(db)
    s = report["summary"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Records", s["total_records"])
    c2.metric("Present + Late", s["present"] + s["late"])
    c3.metric("Absent", s["absent"])
    c4.metric("Overall %", f"{s['attendance_percentage']}%")

    d1, d2, d3 = st.columns(3)
    d1.download_button("Download Excel (.xlsx)", data=export_report_xlsx(report), file_name="quickattend_report.xlsx")
    d2.download_button("Download CSV", data=export_report_csv(report), file_name="quickattend_report.csv", mime="text/csv")
    d3.download_button("Download PDF", data=export_report_pdf(report), file_name="quickattend_report.pdf", mime="application/pdf")

    tab_rec, tab_stu, tab_def, tab_aud = st.tabs(["All Records", "Student-Wise %", "Defaulters", "Audit Trail"])
    with tab_rec:
        if report["records"]:
            st.dataframe(pd.DataFrame(report["records"]), use_container_width=True, hide_index=True)
        else:
            st.info("No records found.")
    with tab_stu:
        if report["student_wise"]:
            st.dataframe(pd.DataFrame(report["student_wise"]), use_container_width=True, hide_index=True)
    with tab_def:
        if report["defaulters"]:
            st.dataframe(pd.DataFrame(report["defaulters"]), use_container_width=True, hide_index=True)
        else:
            st.success("No students currently below the defaulter threshold.")
    with tab_aud:
        logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(50).all()
        st.dataframe(
            pd.DataFrame([
                {"Time": str(l.created_at), "Actor": l.actor_email, "Role": l.actor_role, "Action": l.action, "Reason": l.reason}
                for l in logs
            ]),
            use_container_width=True,
            hide_index=True,
        )


def render_settings(db, actor: User):
    st.header("System Settings & Biometric Security")
    rows = db.query(SystemSetting).order_by(SystemSetting.key).all()
    with st.form("settings_form_st"):
        updated_vals = {}
        for r in rows:
            updated_vals[r.key] = st.text_input(f"{r.key} ({r.description})", value=r.value)
        if st.form_submit_button("Save Settings", type="primary"):
            for r in rows:
                r.value = updated_vals[r.key]
                r.updated_by_user_id = actor.id
            write_audit_log(db, actor=actor, action="SETTINGS_UPDATED_STREAMLIT", resource_type="system_settings")
            db.commit()
            st.success("Settings updated.")


def main():
    db = SessionLocal()
    try:
        user = get_session_user(db)
        if not user:
            render_login()
            return

        role = user.role.name.upper() if user.role else "STUDENT"
        with st.sidebar:
            if ICON_PATH.exists():
                st.image(str(ICON_PATH), width=52)
            st.markdown("### QuickAttend")
            st.caption(f"{user.full_name} ({role})")

            if role == "ADMIN":
                pages = ["Dashboard", "Students", "Face Registration", "Classes & Subjects", "Live Attendance", "Reports & Records", "Settings"]
            elif role == "TEACHER":
                pages = ["Dashboard", "Students", "Face Registration", "Classes & Subjects", "Live Attendance", "Reports & Records"]
            else:
                pages = ["Dashboard"]

            choice = st.radio("Navigation", pages)
            st.divider()
            if st.button("Logout", use_container_width=True):
                st.session_state.clear()
                st.rerun()

        if choice == "Dashboard":
            render_dashboard(db, user, role)
        elif choice == "Students":
            render_students(db, user, role)
        elif choice == "Face Registration":
            render_face_registration(db, user)
        elif choice == "Classes & Subjects":
            render_academics(db, user, role)
        elif choice == "Live Attendance":
            render_live_attendance(db, user)
        elif choice == "Reports & Records":
            render_reports_and_records(db, user, role)
        elif choice == "Settings":
            render_settings(db, user)
    finally:
        db.close()


if __name__ == "__main__":
    main()
