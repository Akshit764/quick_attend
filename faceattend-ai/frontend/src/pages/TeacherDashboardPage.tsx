import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Camera, BookOpen, Users, Calendar } from "lucide-react";
import { Layout } from "@/components/Layout";
import { Badge, Button, Card, CardContent, CardHeader } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";

interface TeacherDash {
  assigned_classes: Array<{
    id: number;
    name: string;
    code: string;
    semester: number;
    section: string;
    student_count: number;
    subjects: Array<{ id: number; name: string; code: string }>;
  }>;
  summary: {
    total_records: number;
    present: number;
    late: number;
    absent: number;
    attendance_percentage: number;
  };
  recent_sessions: Array<{
    id: number;
    session_name: string;
    class_name: string;
    subject_name: string;
    session_date: string;
    status: string;
  }>;
}

export function TeacherDashboardPage() {
  const [data, setData] = useState<TeacherDash | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    apiRequest<TeacherDash>("/dashboard/teacher").then(setData);
  }, []);

  return (
    <Layout
      title="Teacher Dashboard"
      subtitle="Manage your assigned classes and launch AI face attendance sessions"
    >
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4 bg-gradient-to-r from-[#0f172a] to-[#312e81] text-white rounded-2xl p-6 shadow-lg">
          <div>
            <h2 className="text-xl font-bold">Ready to Take Attendance?</h2>
            <p className="text-sm text-blue-200 mt-1">
              Launch live webcam recognition with anti-spoofing liveness protection.
            </p>
          </div>
          <Button onClick={() => navigate("/live-attendance")} size="lg">
            <Camera className="w-5 h-5" />
            Start Live Attendance
          </Button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
          <Card>
            <CardContent className="p-5">
              <p className="text-xs font-semibold text-slate-500">Assigned Classes</p>
              <p className="text-2xl font-bold mt-2">{data?.assigned_classes.length ?? 0}</p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-5">
              <p className="text-xs font-semibold text-slate-500">30-Day Records</p>
              <p className="text-2xl font-bold mt-2">{data?.summary.total_records ?? 0}</p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-5">
              <p className="text-xs font-semibold text-slate-500">Present + Late</p>
              <p className="text-2xl font-bold text-emerald-600 mt-2">
                {(data?.summary.present ?? 0) + (data?.summary.late ?? 0)}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-5">
              <p className="text-xs font-semibold text-slate-500">Avg Attendance %</p>
              <p className="text-2xl font-bold text-blue-600 mt-2">
                {data?.summary.attendance_percentage ?? 0}%
              </p>
            </CardContent>
          </Card>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card>
            <CardHeader>
              <h3 className="font-semibold text-slate-900">Your Assigned Classes</h3>
            </CardHeader>
            <CardContent className="space-y-4">
              {(data?.assigned_classes || []).length === 0 ? (
                <p className="text-sm text-slate-400">No classes assigned yet.</p>
              ) : (
                data?.assigned_classes.map((cls) => (
                  <div
                    key={cls.id}
                    className="p-4 rounded-xl border border-slate-200 hover:border-blue-300 transition-colors"
                  >
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="font-semibold text-slate-900">{cls.name}</p>
                        <p className="text-xs text-slate-500">
                          {cls.code} • Sem {cls.semester} • Section {cls.section}
                        </p>
                      </div>
                      <Badge variant="info">
                        <Users className="w-3 h-3" /> {cls.student_count} students
                      </Badge>
                    </div>
                    <div className="mt-3 flex flex-wrap gap-2">
                      {cls.subjects.map((sub) => (
                        <span
                          key={sub.id}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-100 text-xs font-medium text-slate-700"
                        >
                          <BookOpen className="w-3 h-3 text-purple-600" />
                          {sub.code}: {sub.name}
                        </span>
                      ))}
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <h3 className="font-semibold text-slate-900">Recent Sessions</h3>
            </CardHeader>
            <CardContent className="space-y-3">
              {(data?.recent_sessions || []).length === 0 ? (
                <p className="text-sm text-slate-400">No sessions conducted yet.</p>
              ) : (
                data?.recent_sessions.map((s) => (
                  <div
                    key={s.id}
                    className="flex items-center justify-between p-3 rounded-xl bg-slate-50"
                  >
                    <div>
                      <p className="text-sm font-semibold text-slate-900">{s.session_name}</p>
                      <p className="text-xs text-slate-500 flex items-center gap-1 mt-0.5">
                        <Calendar className="w-3 h-3" /> {s.session_date} • {s.class_name} ({s.subject_name})
                      </p>
                    </div>
                    <Badge variant={s.status === "ACTIVE" ? "info" : "success"}>
                      {s.status}
                    </Badge>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </Layout>
  );
}
