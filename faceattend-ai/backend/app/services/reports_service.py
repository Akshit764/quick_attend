from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import date
from typing import Any, Optional

from fpdf import FPDF
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy.orm import Session, joinedload

from app.models.models import AttendanceRecord, ClassRoom, Enrollment, Student, Subject
from app.services.settings_service import get_setting_float


def query_attendance_records(
    db: Session,
    *,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    student_id: Optional[int] = None,
    class_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    department_id: Optional[int] = None,
    semester: Optional[int] = None,
    status: Optional[str] = None,
    allowed_class_ids: Optional[list[int]] = None,
) -> list[AttendanceRecord]:
    q = db.query(AttendanceRecord).options(
        joinedload(AttendanceRecord.student).joinedload(Student.department),
        joinedload(AttendanceRecord.classroom),
        joinedload(AttendanceRecord.subject),
        joinedload(AttendanceRecord.session),
    )
    if start_date:
        q = q.filter(AttendanceRecord.attendance_date >= start_date)
    if end_date:
        q = q.filter(AttendanceRecord.attendance_date <= end_date)
    if student_id:
        q = q.filter(AttendanceRecord.student_id == student_id)
    if class_id:
        q = q.filter(AttendanceRecord.class_id == class_id)
    if subject_id:
        q = q.filter(AttendanceRecord.subject_id == subject_id)
    if status:
        q = q.filter(AttendanceRecord.status == status)
    if allowed_class_ids is not None:
        if not allowed_class_ids:
            return []
        q = q.filter(AttendanceRecord.class_id.in_(allowed_class_ids))
    if department_id or semester:
        q = q.join(AttendanceRecord.student)
        if department_id:
            q = q.filter(Student.department_id == department_id)
        if semester:
            q = q.filter(Student.semester == semester)

    return q.order_by(AttendanceRecord.attendance_date.desc(), AttendanceRecord.attendance_time.desc()).all()


def build_report_data(
    db: Session,
    *,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    student_id: Optional[int] = None,
    class_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    department_id: Optional[int] = None,
    semester: Optional[int] = None,
    status: Optional[str] = None,
    allowed_class_ids: Optional[list[int]] = None,
) -> dict[str, Any]:
    records = query_attendance_records(
        db,
        start_date=start_date,
        end_date=end_date,
        student_id=student_id,
        class_id=class_id,
        subject_id=subject_id,
        department_id=department_id,
        semester=semester,
        status=status,
        allowed_class_ids=allowed_class_ids,
    )

    defaulter_threshold = get_setting_float(db, "defaulter_threshold_percent", 75.0)
    attended_statuses = {"Present", "Late"}

    total = len(records)
    present_count = sum(1 for r in records if r.status == "Present")
    late_count = sum(1 for r in records if r.status == "Late")
    absent_count = sum(1 for r in records if r.status == "Absent")
    excused_count = sum(1 for r in records if r.status == "Excused")
    attended_count = present_count + late_count
    overall_pct = round((attended_count / total) * 100.0, 2) if total > 0 else 0.0

    # Daily breakdown
    daily_map: dict[str, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "present": 0, "late": 0, "absent": 0, "excused": 0}
    )
    weekly_map: dict[str, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "present": 0, "late": 0, "absent": 0, "excused": 0}
    )
    monthly_map: dict[str, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "present": 0, "late": 0, "absent": 0, "excused": 0}
    )
    student_map: dict[int, dict[str, Any]] = {}
    class_map: dict[int, dict[str, Any]] = {}
    subject_map: dict[int, dict[str, Any]] = {}

    for rec in records:
        d_key = rec.attendance_date.isoformat()
        iso_year, iso_week, _ = rec.attendance_date.isocalendar()
        w_key = f"{iso_year}-W{iso_week:02d}"
        m_key = rec.attendance_date.strftime("%Y-%m")
        s_key = rec.status.lower()

        for bucket in (daily_map[d_key], weekly_map[w_key], monthly_map[m_key]):
            bucket["total"] += 1
            if s_key in bucket:
                bucket[s_key] += 1

        # Student-wise
        if rec.student_id not in student_map:
            student_map[rec.student_id] = {
                "student_id": rec.student_id,
                "roll_number": rec.student.roll_number if rec.student else "",
                "student_name": rec.student.full_name if rec.student else "",
                "total": 0,
                "present": 0,
                "late": 0,
                "absent": 0,
                "excused": 0,
            }
        st_row = student_map[rec.student_id]
        st_row["total"] += 1
        if s_key in st_row:
            st_row[s_key] += 1

        # Class-wise
        if rec.class_id not in class_map:
            class_map[rec.class_id] = {
                "class_id": rec.class_id,
                "class_name": rec.classroom.name if rec.classroom else "",
                "class_code": rec.classroom.code if rec.classroom else "",
                "total": 0,
                "present": 0,
                "late": 0,
                "absent": 0,
                "excused": 0,
            }
        c_row = class_map[rec.class_id]
        c_row["total"] += 1
        if s_key in c_row:
            c_row[s_key] += 1

        # Subject-wise
        if rec.subject_id not in subject_map:
            subject_map[rec.subject_id] = {
                "subject_id": rec.subject_id,
                "subject_name": rec.subject.name if rec.subject else "",
                "subject_code": rec.subject.code if rec.subject else "",
                "total": 0,
                "present": 0,
                "late": 0,
                "absent": 0,
                "excused": 0,
            }
        sub_row = subject_map[rec.subject_id]
        sub_row["total"] += 1
        if s_key in sub_row:
            sub_row[s_key] += 1

    def finalize_pct(row: dict[str, Any]) -> dict[str, Any]:
        tot = row["total"]
        att = row["present"] + row["late"]
        row["attendance_percentage"] = round((att / tot) * 100.0, 2) if tot > 0 else 0.0
        return row

    daily = [finalize_pct({"date": k, **v}) for k, v in sorted(daily_map.items())]
    weekly = [finalize_pct({"week": k, **v}) for k, v in sorted(weekly_map.items())]
    monthly = [finalize_pct({"month": k, **v}) for k, v in sorted(monthly_map.items())]
    student_wise = [finalize_pct(v) for v in sorted(student_map.values(), key=lambda x: x["roll_number"])]
    class_wise = [finalize_pct(v) for v in sorted(class_map.values(), key=lambda x: x["class_name"])]
    subject_wise = [finalize_pct(v) for v in sorted(subject_map.values(), key=lambda x: x["subject_name"])]
    defaulters = [row for row in student_wise if row["attendance_percentage"] < defaulter_threshold]

    flat_records = [
        {
            "id": r.id,
            "date": r.attendance_date.isoformat(),
            "time": r.attendance_time.strftime("%H:%M:%S") if r.attendance_time else "",
            "roll_number": r.student.roll_number if r.student else "",
            "student_name": r.student.full_name if r.student else "",
            "class_name": r.classroom.name if r.classroom else "",
            "subject_name": r.subject.name if r.subject else "",
            "session_name": r.session.session_name if r.session else "",
            "status": r.status,
            "recognition_method": r.recognition_method,
            "verification_status": r.verification_status,
            "confidence_score": r.confidence_score,
        }
        for r in records
    ]

    return {
        "summary": {
            "total_records": total,
            "present": present_count,
            "late": late_count,
            "absent": absent_count,
            "excused": excused_count,
            "attendance_percentage": overall_pct,
            "defaulter_threshold_percent": defaulter_threshold,
            "defaulter_count": len(defaulters),
        },
        "daily": daily,
        "weekly": weekly,
        "monthly": monthly,
        "student_wise": student_wise,
        "class_wise": class_wise,
        "subject_wise": subject_wise,
        "defaulters": defaulters,
        "records": flat_records,
    }


def export_report_csv(report: dict[str, Any]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Date",
            "Time",
            "Roll Number",
            "Student Name",
            "Class",
            "Subject",
            "Session",
            "Status",
            "Method",
            "Verification",
            "Confidence",
        ]
    )
    for r in report["records"]:
        writer.writerow(
            [
                r["date"],
                r["time"],
                r["roll_number"],
                r["student_name"],
                r["class_name"],
                r["subject_name"],
                r["session_name"],
                r["status"],
                r["recognition_method"],
                r["verification_status"],
                f"{r['confidence_score']:.2%}" if r["confidence_score"] is not None else "-",
            ]
        )
    return buf.getvalue().encode("utf-8-sig")


def export_report_xlsx(report: dict[str, Any]) -> bytes:
    wb = Workbook()
    ws_summary = wb.active
    ws_summary.title = "Summary"
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    ws_summary.append(["QuickAttend - Attendance Report Summary"])
    ws_summary["A1"].font = Font(size=14, bold=True)
    ws_summary.append([])
    for key, val in report["summary"].items():
        ws_summary.append([key.replace("_", " ").title(), val])

    ws_records = wb.create_sheet("Attendance Records")
    headers = [
        "Date",
        "Time",
        "Roll Number",
        "Student Name",
        "Class",
        "Subject",
        "Session",
        "Status",
        "Method",
        "Verification",
        "Confidence",
    ]
    ws_records.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws_records.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font

    for r in report["records"]:
        ws_records.append(
            [
                r["date"],
                r["time"],
                r["roll_number"],
                r["student_name"],
                r["class_name"],
                r["subject_name"],
                r["session_name"],
                r["status"],
                r["recognition_method"],
                r["verification_status"],
                round(r["confidence_score"] * 100, 2) if r["confidence_score"] is not None else None,
            ]
        )

    ws_students = wb.create_sheet("Student-Wise %")
    s_headers = ["Roll Number", "Student Name", "Total", "Present", "Late", "Absent", "Excused", "Attendance %"]
    ws_students.append(s_headers)
    for col_idx in range(1, len(s_headers) + 1):
        cell = ws_students.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
    for s in report["student_wise"]:
        ws_students.append(
            [
                s["roll_number"],
                s["student_name"],
                s["total"],
                s["present"],
                s["late"],
                s["absent"],
                s["excused"],
                s["attendance_percentage"],
            ]
        )

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def export_report_pdf(report: dict[str, Any]) -> bytes:
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "QuickAttend - Attendance Report", ln=True)

    summary = report["summary"]
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(
        0,
        7,
        f"Total Records: {summary['total_records']} | Present: {summary['present']} | "
        f"Late: {summary['late']} | Absent: {summary['absent']} | Excused: {summary['excused']} | "
        f"Overall Attendance: {summary['attendance_percentage']}%",
        ln=True,
    )
    pdf.ln(3)

    col_widths = [24, 18, 28, 42, 42, 42, 22, 28, 30]
    headers = ["Date", "Time", "Roll No", "Student", "Class", "Subject", "Status", "Method", "Confidence"]
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(30, 41, 59)
    pdf.set_text_color(255, 255, 255)
    for w, h in zip(col_widths, headers):
        pdf.cell(w, 8, h, border=1, fill=True)
    pdf.ln()

    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(15, 23, 42)
    for r in report["records"][:300]:
        conf = f"{r['confidence_score'] * 100:.1f}%" if r["confidence_score"] is not None else "-"
        vals = [
            r["date"][:10],
            r["time"][:8],
            r["roll_number"][:14],
            r["student_name"][:22],
            r["class_name"][:22],
            r["subject_name"][:22],
            r["status"][:10],
            r["recognition_method"][:14],
            conf,
        ]
        for w, val in zip(col_widths, vals):
            pdf.cell(w, 7, str(val), border=1)
        pdf.ln()

    raw = pdf.output()
    return bytes(raw) if isinstance(raw, (bytearray, bytes)) else raw.encode("latin-1")
