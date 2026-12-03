import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import { Layout } from "@/components/Layout";
import { Badge, Button, Card, CardContent, CardHeader, Input, Select } from "@/components/ui/primitives";
import { apiDownload, apiRequest } from "@/lib/api";
import type { ClassRoom, Department, Student, Subject } from "@/types";

interface ReportPayload {
  summary: {
    total_records: number;
    present: number;
    late: number;
    absent: number;
    excused: number;
    attendance_percentage: number;
    defaulter_threshold_percent: number;
    defaulter_count: number;
  };
  daily: Array<{ date: string; total: number; present: number; late: number; absent: number; attendance_percentage: number }>;
  weekly: Array<{ week: string; total: number; present: number; late: number; absent: number; attendance_percentage: number }>;
  monthly: Array<{ month: string; total: number; present: number; late: number; absent: number; attendance_percentage: number }>;
  student_wise: Array<{ student_id: number; roll_number: string; student_name: string; total: number; present: number; late: number; absent: number; attendance_percentage: number }>;
  class_wise: Array<{ class_id: number; class_code: string; class_name: string; total: number; present: number; late: number; absent: number; attendance_percentage: number }>;
  subject_wise: Array<{ subject_id: number; subject_code: string; subject_name: string; total: number; present: number; late: number; absent: number; attendance_percentage: number }>;
  defaulters: Array<{ student_id: number; roll_number: string; student_name: string; total: number; present: number; late: number; absent: number; attendance_percentage: number }>;
}

export function ReportsPage() {
  const [report, setReport] = useState<ReportPayload | null>(null);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [classes, setClasses] = useState<ClassRoom[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [students, setStudents] = useState<Student[]>([]);

  const [filters, setFilters] = useState({
    start_date: "",
    end_date: "",
    department_id: "",
    class_id: "",
    subject_id: "",
    student_id: "",
    semester: "",
    status: "",
  });

  const [view, setView] = useState<
    "daily" | "weekly" | "monthly" | "student_wise" | "class_wise" | "subject_wise" | "defaulters"
  >("student_wise");

  const buildQuery = () => {
    const p = new URLSearchParams();
    Object.entries(filters).forEach(([k, v]) => {
      if (v) p.set(k, v);
    });
    return p.toString();
  };

  const fetchReport = async () => {
    const q = buildQuery();
    const data = await apiRequest<ReportPayload>(`/attendance/reports${q ? `?${q}` : ""}`);
    setReport(data);
  };

  useEffect(() => {
    Promise.all([
      apiRequest<Department[]>("/departments"),
      apiRequest<ClassRoom[]>("/classes"),
      apiRequest<Subject[]>("/subjects"),
      apiRequest<Student[]>("/students"),
    ]).then(([d, c, sub, stu]) => {
      setDepartments(d);
      setClasses(c);
      setSubjects(sub);
      setStudents(stu);
    });
    fetchReport();
  }, []);

  const handleExport = async (fmt: "xlsx" | "csv" | "pdf") => {
    const q = buildQuery();
    await apiDownload(
      `/attendance/reports/export?format=${fmt}${q ? `&${q}` : ""}`,
      `attendance_report.${fmt}`
    );
  };

  return (
    <Layout title="Attendance Reports & Exports" subtitle="Filter analytics and export to Excel (.xlsx), CSV, or PDF">
      <div className="space-y-6">
        <Card>
          <CardContent className="p-5 space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Start Date</label>
                <Input type="date" value={filters.start_date} onChange={(e) => setFilters({ ...filters, start_date: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">End Date</label>
                <Input type="date" value={filters.end_date} onChange={(e) => setFilters({ ...filters, end_date: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Department</label>
                <Select value={filters.department_id} onChange={(e) => setFilters({ ...filters, department_id: e.target.value })}>
                  <option value="">All Departments</option>
                  {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </Select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Class</label>
                <Select value={filters.class_id} onChange={(e) => setFilters({ ...filters, class_id: e.target.value })}>
                  <option value="">All Classes</option>
                  {classes.map((c) => <option key={c.id} value={c.id}>{c.code} — {c.name}</option>)}
                </Select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Subject</label>
                <Select value={filters.subject_id} onChange={(e) => setFilters({ ...filters, subject_id: e.target.value })}>
                  <option value="">All Subjects</option>
                  {subjects.map((s) => <option key={s.id} value={s.id}>{s.code} — {s.name}</option>)}
                </Select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Student</label>
                <Select value={filters.student_id} onChange={(e) => setFilters({ ...filters, student_id: e.target.value })}>
                  <option value="">All Students</option>
                  {students.map((st) => <option key={st.id} value={st.id}>{st.roll_number} — {st.full_name}</option>)}
                </Select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Semester</label>
                <Input type="number" min={1} max={12} placeholder="Any" value={filters.semester} onChange={(e) => setFilters({ ...filters, semester: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Status</label>
                <Select value={filters.status} onChange={(e) => setFilters({ ...filters, status: e.target.value })}>
                  <option value="">All</option>
                  <option value="Present">Present</option>
                  <option value="Late">Late</option>
                  <option value="Absent">Absent</option>
                  <option value="Excused">Excused</option>
                </Select>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100">
              <Button onClick={fetchReport}>Generate Report</Button>
              <div className="flex flex-wrap gap-2">
                <Button variant="outline" onClick={() => handleExport("xlsx")}>
                  <FileSpreadsheet className="w-4 h-4 text-emerald-600" /> Export Excel (.xlsx)
                </Button>
                <Button variant="outline" onClick={() => handleExport("csv")}>
                  <Download className="w-4 h-4 text-blue-600" /> Export CSV
                </Button>
                <Button variant="outline" onClick={() => handleExport("pdf")}>
                  <FileText className="w-4 h-4 text-rose-600" /> Export PDF
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>

        {report && (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
              <Card><CardContent className="p-4"><p className="text-xs text-slate-500">Total Records</p><p className="text-2xl font-bold mt-1">{report.summary.total_records}</p></CardContent></Card>
              <Card><CardContent className="p-4"><p className="text-xs text-slate-500">Present + Late</p><p className="text-2xl font-bold text-emerald-600 mt-1">{report.summary.present + report.summary.late}</p></CardContent></Card>
              <Card><CardContent className="p-4"><p className="text-xs text-slate-500">Absent</p><p className="text-2xl font-bold text-rose-600 mt-1">{report.summary.absent}</p></CardContent></Card>
              <Card><CardContent className="p-4"><p className="text-xs text-slate-500">Overall %</p><p className="text-2xl font-bold text-blue-600 mt-1">{report.summary.attendance_percentage}%</p></CardContent></Card>
              <Card><CardContent className="p-4"><p className="text-xs text-slate-500">Defaulters (&lt;{report.summary.defaulter_threshold_percent}%)</p><p className="text-2xl font-bold text-amber-600 mt-1">{report.summary.defaulter_count}</p></CardContent></Card>
            </div>

            <div className="flex flex-wrap gap-2">
              {(
                [
                  ["student_wise", "Student-wise"],
                  ["class_wise", "Class-wise"],
                  ["subject_wise", "Subject-wise"],
                  ["daily", "Daily"],
                  ["weekly", "Weekly"],
                  ["monthly", "Monthly"],
                  ["defaulters", "Defaulter List"],
                ] as const
              ).map(([key, label]) => (
                <Button
                  key={key}
                  size="sm"
                  variant={view === key ? "primary" : "outline"}
                  onClick={() => setView(key)}
                >
                  {label}
                </Button>
              ))}
            </div>

            <Card>
              <CardHeader>
                <h3 className="font-semibold text-slate-900 capitalize">
                  {view.replace("_", " ")} Report
                </h3>
              </CardHeader>
              <CardContent className="p-0 overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="px-5 py-3 text-left">Label</th>
                      <th className="px-5 py-3 text-left">Total</th>
                      <th className="px-5 py-3 text-left">Present</th>
                      <th className="px-5 py-3 text-left">Late</th>
                      <th className="px-5 py-3 text-left">Absent</th>
                      <th className="px-5 py-3 text-left">Attendance %</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(report[view] as Array<Record<string, unknown>>).length === 0 ? (
                      <tr>
                        <td colSpan={6} className="px-5 py-8 text-center text-slate-400">
                          No data in this report view.
                        </td>
                      </tr>
                    ) : (
                      (report[view] as Array<Record<string, unknown>>).map((row, idx) => {
                        const label =
                          row.student_name
                            ? `${row.roll_number} — ${row.student_name}`
                            : row.class_name
                            ? `${row.class_code} — ${row.class_name}`
                            : row.subject_name
                            ? `${row.subject_code} — ${row.subject_name}`
                            : String(row.date || row.week || row.month || "");
                        const pct = Number(row.attendance_percentage || 0);
                        return (
                          <tr key={idx}>
                            <td className="px-5 py-3 font-medium text-slate-900">{label}</td>
                            <td className="px-5 py-3">{String(row.total)}</td>
                            <td className="px-5 py-3 text-emerald-700">{String(row.present)}</td>
                            <td className="px-5 py-3 text-amber-700">{String(row.late)}</td>
                            <td className="px-5 py-3 text-rose-700">{String(row.absent)}</td>
                            <td className="px-5 py-3">
                              <Badge variant={pct >= report.summary.defaulter_threshold_percent ? "success" : "danger"}>
                                {pct}%
                              </Badge>
                            </td>
                          </tr>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </CardContent>
            </Card>
          </>
        )}
      </div>
    </Layout>
  );
}
