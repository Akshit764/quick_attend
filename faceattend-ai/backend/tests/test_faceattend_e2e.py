from __future__ import annotations

import base64
from pathlib import Path

import cv2
import numpy as np


FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _file_to_b64(path: Path) -> str:
    data = path.read_bytes()
    return "data:image/jpeg;base64," + base64.b64encode(data).decode("utf-8")


def _arr_to_b64(bgr: np.ndarray) -> str:
    ok, buf = cv2.imencode(".jpg", bgr)
    assert ok
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("utf-8")


def _make_natural_motion_frames(path: Path) -> list[str]:
    """Create a realistic sequence of slightly shifted/illuminated frames simulating live webcam micro-motion."""
    img = cv2.imread(str(path))
    assert img is not None
    h, w = img.shape[:2]
    frames = []
    for dx, dy, beta in [(0, 0, 0), (4, 2, 4), (-3, 3, -3)]:
        M = np.float32([[1, 0, dx], [0, 1, dy]])
        shifted = cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REFLECT)
        adjusted = cv2.convertScaleAbs(shifted, alpha=1.0, beta=beta)
        frames.append(_arr_to_b64(adjusted))
    return frames


def _login(client, email: str, password: str) -> dict:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()


def test_login_auth_and_refresh(client):
    bad = client.post("/api/auth/login", json={"email": "admin@faceattend.ai", "password": "wrong"})
    assert bad.status_code == 401

    data = _login(client, "admin@faceattend.ai", "Admin@123")
    assert data["user"]["role"] == "ADMIN"
    assert "access_token" in data

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "admin@faceattend.ai"

    ref = client.post("/api/auth/refresh", json={"refresh_token": data["refresh_token"]})
    assert ref.status_code == 200
    assert "access_token" in ref.json()

    # Public registration cannot create ADMIN
    forb = client.post(
        "/api/auth/register",
        json={
            "full_name": "Attacker",
            "email": "hack@test.com",
            "password": "Password123",
            "role": "ADMIN",
        },
    )
    assert forb.status_code == 403


def test_rbac_permissions(client):
    student_auth = _login(client, "student@faceattend.ai", "Student@123")
    s_headers = {"Authorization": f"Bearer {student_auth['access_token']}"}
    student_id = student_auth["user"]["student_id"]

    # Student cannot create students or view settings/audit or register faces
    assert client.post("/api/students", json={}, headers=s_headers).status_code in (403, 422)
    assert client.get("/api/students", headers=s_headers).status_code == 403
    assert client.post("/api/attendance/mark", json={"session_id": 1, "student_id": student_id}, headers=s_headers).status_code == 403
    assert client.get("/api/attendance/reports", headers=s_headers).status_code == 403

    # Student can access their own attendance summary
    own = client.get(f"/api/attendance/student/{student_id}", headers=s_headers)
    assert own.status_code == 200
    assert own.json()["student"]["id"] == student_id


def test_student_registration_and_face_enrollment_and_recognition_workflow(client):
    admin_auth = _login(client, "admin@faceattend.ai", "Admin@123")
    teacher_auth = _login(client, "teacher@faceattend.ai", "Teacher@123")
    a_headers = {"Authorization": f"Bearer {admin_auth['access_token']}"}
    t_headers = {"Authorization": f"Bearer {teacher_auth['access_token']}"}

    classes = client.get("/api/classes", headers=a_headers).json()
    assert len(classes) >= 1
    class_id = classes[0]["id"]

    subjects = client.get(f"/api/subjects?class_id={class_id}", headers=a_headers).json()
    assert len(subjects) >= 1
    subject_id = subjects[0]["id"]

    # 1. Create a new student
    st_res = client.post(
        "/api/students",
        headers=a_headers,
        json={
            "full_name": "Rohan Verma",
            "roll_number": "CSE2026099",
            "email": "rohan.verma@faceattend.ai",
            "phone": "+91-9998887776",
            "semester": 5,
            "section": "A",
            "class_ids": [class_id],
            "biometric_consent_given": True,
        },
    )
    assert st_res.status_code == 201, st_res.text
    student = st_res.json()
    student_id = student["id"]

    # 2. Reject face registration without informed consent
    img_a1 = _file_to_b64(FIXTURES / "person_a_1.jpg")
    no_consent = client.post(
        "/api/face/register",
        headers=a_headers,
        json={
            "student_id": student_id,
            "consent_given": False,
            "images": [{"angle_label": "front", "image_base64": img_a1}],
        },
    )
    assert no_consent.status_code == 400

    # 3. Reject blank image (0 faces)
    blank = np.zeros((240, 240, 3), dtype=np.uint8)
    no_face = client.post(
        "/api/face/register",
        headers=a_headers,
        json={
            "student_id": student_id,
            "consent_given": True,
            "images": [{"angle_label": "front", "image_base64": _arr_to_b64(blank)}],
        },
    )
    assert no_face.status_code == 422

    # 4. Reject multi-face image (>1 face)
    p1 = cv2.imread(str(FIXTURES / "person_a_1.jpg"))
    p2 = cv2.imread(str(FIXTURES / "person_b_1.jpg"))
    scale = p1.shape[0] / p2.shape[0]
    p2_resized = cv2.resize(p2, (int(p2.shape[1] * scale), p1.shape[0]))
    two_faces = np.hstack([p1, p2_resized])
    multi_face_res = client.post(
        "/api/face/register",
        headers=a_headers,
        json={
            "student_id": student_id,
            "consent_given": True,
            "images": [{"angle_label": "front", "image_base64": _arr_to_b64(two_faces)}],
        },
    )
    assert multi_face_res.status_code == 422

    # 5. Enroll real face image (Person A) & verify embedding is NOT exposed in student API
    reg_res = client.post(
        "/api/face/register",
        headers=a_headers,
        json={
            "student_id": student_id,
            "consent_given": True,
            "images": [{"angle_label": "front", "image_base64": img_a1}],
        },
    )
    assert reg_res.status_code == 200, reg_res.text
    assert reg_res.json()["embeddings_stored"] == 1
    assert "embedding" not in reg_res.json()

    # 6. Teacher starts an attendance session
    sess_res = client.post(
        "/api/attendance/start",
        headers=t_headers,
        json={
            "class_id": class_id,
            "subject_id": subject_id,
            "session_name": "CV Unit Test Lecture",
        },
    )
    assert sess_res.status_code == 201, sess_res.text
    session_id = sess_res.json()["id"]

    # 7. Liveness Spoof Check: identical static frames must FAIL liveness and NOT mark attendance
    img_a2 = _file_to_b64(FIXTURES / "person_a_2.jpg")
    spoof_res = client.post(
        "/api/face/recognize",
        headers=t_headers,
        json={
            "session_id": session_id,
            "image_base64": img_a2,
            "liveness_frames_base64": [img_a2, img_a2],
        },
    )
    assert spoof_res.status_code == 200, spoof_res.text
    spoof_body = spoof_res.json()
    assert spoof_body["faces_detected"] >= 1
    assert spoof_body["results"][0]["recognition_status"] == "LIVENESS_FAILED"
    assert spoof_body["present_count"] == 0

    # 8. Real Live Recognition Check: Person A (different photo person_a_2) with natural micro-motion frames
    live_seq = _make_natural_motion_frames(FIXTURES / "person_a_2.jpg")
    match_res = client.post(
        "/api/face/recognize",
        headers=t_headers,
        json={
            "session_id": session_id,
            "image_base64": live_seq[-1],
            "liveness_frames_base64": live_seq[:-1],
        },
    )
    assert match_res.status_code == 200, match_res.text
    match_body = match_res.json()
    assert match_body["results"][0]["recognition_status"] == "MARKED"
    assert match_body["results"][0]["student_id"] == student_id
    assert match_body["results"][0]["confidence"] >= 0.58
    assert match_body["present_count"] == 1

    # 9. Duplicate attendance prevention: recognizing same student again returns DUPLICATE, not a 2nd record
    dup_res = client.post(
        "/api/face/recognize",
        headers=t_headers,
        json={
            "session_id": session_id,
            "image_base64": live_seq[-1],
            "liveness_frames_base64": live_seq[:-1],
        },
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["results"][0]["recognition_status"] == "DUPLICATE"
    assert dup_res.json()["present_count"] == 1

    # Manual duplicate mark also rejected with 409
    dup_manual = client.post(
        "/api/attendance/mark",
        headers=t_headers,
        json={
            "session_id": session_id,
            "student_id": student_id,
            "status": "Present",
            "reason": "Duplicate test",
        },
    )
    assert dup_manual.status_code == 409

    # 10. Unknown face rejection: Person B must NOT be matched or marked present
    unknown_seq = _make_natural_motion_frames(FIXTURES / "person_b_1.jpg")
    unk_res = client.post(
        "/api/face/recognize",
        headers=t_headers,
        json={
            "session_id": session_id,
            "image_base64": unknown_seq[-1],
            "liveness_frames_base64": unknown_seq[:-1],
        },
    )
    assert unk_res.status_code == 200
    assert unk_res.json()["results"][0]["recognition_status"] in ("UNKNOWN", "LOW_CONFIDENCE")
    assert unk_res.json()["present_count"] == 1

    # 11. End session -> marks remaining enrolled student (Aarav Mehta) Absent
    end_res = client.post(f"/api/attendance/{session_id}/end?mark_remaining_absent=true", headers=t_headers)
    assert end_res.status_code == 200
    assert end_res.json()["status"] == "COMPLETED"

    # 12. Manual correction with mandatory reason + Audit log check
    recs = client.get(f"/api/attendance?session_id={session_id}", headers=t_headers).json()
    absent_rec = next(r for r in recs if r["status"] == "Absent")
    corr_res = client.put(
        f"/api/attendance/{absent_rec['id']}",
        headers=t_headers,
        json={"status": "Excused", "reason": "Approved medical leave"},
    )
    assert corr_res.status_code == 200
    assert corr_res.json()["status"] == "Excused"

    logs = client.get("/api/audit-logs?action=ATTENDANCE_CORRECTED", headers=t_headers).json()
    assert any(l["reason"] == "Approved medical leave" for l in logs)

    # 13. Attendance percentage & Reports + Excel/CSV/PDF exports
    st_summary = client.get(f"/api/attendance/student/{student_id}", headers=a_headers).json()
    assert st_summary["summary"]["attendance_percentage"] == 100.0

    rep = client.get("/api/attendance/reports", headers=t_headers)
    assert rep.status_code == 200
    assert rep.json()["summary"]["total_records"] >= 2

    csv_exp = client.get("/api/attendance/reports/export?format=csv", headers=t_headers)
    assert csv_exp.status_code == 200
    assert b"CSE2026099" in csv_exp.content

    xlsx_exp = client.get("/api/attendance/reports/export?format=xlsx", headers=t_headers)
    assert xlsx_exp.status_code == 200
    assert xlsx_exp.content[:2] == b"PK"  # ZIP/XLSX magic header

    pdf_exp = client.get("/api/attendance/reports/export?format=pdf", headers=t_headers)
    assert pdf_exp.status_code == 200
    assert pdf_exp.content[:4] == b"%PDF"

    # 14. Biometric deletion works cleanly
    del_bio = client.delete(f"/api/face/{student_id}", headers=a_headers)
    assert del_bio.status_code == 200

    # Student cannot access another student's profile
    s_auth = _login(client, "student@faceattend.ai", "Student@123")
    s_headers = {"Authorization": f"Bearer {s_auth['access_token']}"}
    assert client.get(f"/api/attendance/student/{student_id}", headers=s_headers).status_code == 403


def test_security_and_file_firewall(client):
    admin_auth = _login(client, "admin@faceattend.ai", "Admin@123")
    a_headers = {"Authorization": f"Bearer {admin_auth['access_token']}"}

    # 1. Security headers present
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.headers.get("x-content-type-options") == "nosniff"
    assert health.headers.get("x-frame-options") == "DENY"

    # 2. Firewall blocks path traversal attempt
    traversal = client.get("/api/students/..%2e..%2fetc/passwd", headers=a_headers)
    assert traversal.status_code == 400

    # 3. File firewall rejects HTML/script payload disguised as base64 image
    fake_script_b64 = "data:image/jpeg;base64," + base64.b64encode(b"<html><script>alert(1)</script></html>").decode()
    bad_upload = client.post(
        "/api/face/quality-check",
        headers=a_headers,
        json={"image_base64": fake_script_b64},
    )
    assert bad_upload.status_code == 400
    assert "firewall" in bad_upload.json()["detail"].lower()

