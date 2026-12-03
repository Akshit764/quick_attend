import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  CheckCircle2,
  GraduationCap,
  Percent,
  School,
  Users,
  XCircle,
} from "lucide-react";
import { Layout } from "@/components/Layout";
import { Badge, Card, CardContent, CardHeader } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";

interface AdminDashboardData {
  stats: {
    total_students: number;
    total_teachers: number;
    total_classes: number;
    registered_faces: number;
    present_today: number;
    absent_today: number;
    attendance_percentage: number;
  };
  charts: {
    daily: Array<{ date: string; present: number; late: number; absent: number; attendance_percentage: number }>;
    weekly: Array<{ week: string; present: number; absent: number; attendance_percentage: number }>;
    monthly: Array<{ month: string; present: number; absent: number; attendance_percentage: number }>;
    class_wise: Array<{ class_name: string; class_code: string; attendance_percentage: number; present: number; absent: number }>;
  };
  recent_activity: {
    latest_attendance: Array<{
      id: number;
      student_name: string;
      roll_number: string;
      class_name: string;
      subject_name: string;
      status: string;
      method: string;
      confidence_score?: number | null;
      attendance_time: string;
    }>;
    new_students: Array<{
      id: number;
      full_name: string;
      roll_number: string;
      department_name?: string | null;
      face_registered: boolean;
      created_at: string;
    }>;
    recent_sessions: Array<{
      id: number;
      session_name: string;
      class_name: string;
      subject_name: string;
      teacher_name: string;
      session_date: string;
      status: string;
    }>;
  };
}

export function AdminDashboardPage() {
  const [data, setData] = useState<AdminDashboardData | null>(null);
  const [trendMode, setTrendMode] = useState<"daily" | "weekly" | "monthly">("daily");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest<AdminDashboardData>("/dashboard/admin")
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  const stats = data?.stats;
  const statCards = [
    {
      label: "Total Students",
      value: stats?.total_students ?? 0,
      sub: `${stats?.registered_faces ?? 0} face enrolled`,
      icon: GraduationCap,
      color: "from-blue-500 to-blue-600",
    },
    {
      label: "Total Teachers",
      value: stats?.total_teachers ?? 0,
      sub: "Active faculty",
      icon: Users,
      color: "from-purple-500 to-indigo-600",
    },
    {
      label: "Total Classes",
      value: stats?.total_classes ?? 0,
      sub: "Academic cohorts",
      icon: School,
      color: "from-indigo-500 to-blue-600",
    },
    {
      label: "Present Today",
      value: stats?.present_today ?? 0,
      sub: "Verified check-ins",
      icon: CheckCircle2,
      color: "from-emerald-500 to-teal-600",
    },
    {
      label: "Absent Today",
      value: stats?.absent_today ?? 0,
      sub: "Missed sessions",
      icon: XCircle,
      color: "from-rose-500 to-pink-600",
    },
    {
      label: "Attendance %",
      value: `${stats?.attendance_percentage ?? 0}%`,
      sub: "Overall rate",
      icon: Percent,
      color: "from-violet-500 to-purple-600",
    },
  ];

  const trendData =
    trendMode === "daily"
      ? data?.charts.daily || []
      : trendMode === "weekly"
      ? data?.charts.weekly || []
      : data?.charts.monthly || [];
  const xKey = trendMode === "daily" ? "date" : trendMode === "weekly" ? "week" : "month";

  return (
    <Layout
      title="Administrator Dashboard"
      subtitle="Real-time institutional overview from live database records"
    >
      {loading ? (
        <div className="py-20 text-center text-slate-500">Loading analytics...</div>
      ) : (
        <div className="space-y-6">
          {/* Stat Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
            {statCards.map((c) => {
              const Icon = c.icon;
              return (
                <Card key={c.label} className="hover:shadow-md transition-shadow">
                  <CardContent className="p-5">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-slate-500">{c.label}</span>
                      <div
                        className={`h-9 w-9 rounded-xl bg-gradient-to-br ${c.color} flex items-center justify-center text-white shadow-sm`}
                      >
                        <Icon className="w-4 h-4" />
                      </div>
                    </div>
                    <p className="text-2xl font-bold text-slate-900 mt-3">{c.value}</p>
                    <p className="text-xs text-slate-400 mt-1">{c.sub}</p>
                  </CardContent>
                </Card>
              );
            })}
          </div>

          {/* Charts Row */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <div>
                  <h2 className="font-semibold text-slate-900">Attendance Trends</h2>
                  <p className="text-xs text-slate-500">Present vs Absent across periods</p>
                </div>
                <div className="flex gap-1 bg-slate-100 p-1 rounded-lg">
                  {(["daily", "weekly", "monthly"] as const).map((m) => (
                    <button
                      key={m}
                      onClick={() => setTrendMode(m)}
                      className={`px-2.5 py-1 text-xs font-semibold rounded-md capitalize ${
                        trendMode === m ? "bg-white shadow-sm text-blue-600" : "text-slate-600"
                      }`}
                    >
                      {m}
                    </button>
                  ))}
                </div>
              </CardHeader>
              <CardContent className="h-72">
                {trendData.length === 0 ? (
                  <div className="h-full flex items-center justify-center text-sm text-slate-400">
                    No attendance records recorded yet for this period.
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={trendData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey={xKey} tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Line type="monotone" dataKey="present" stroke="#2563eb" strokeWidth={2.5} name="Present" />
                      <Line type="monotone" dataKey="absent" stroke="#e11d48" strokeWidth={2} name="Absent" />
                    </LineChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <h2 className="font-semibold text-slate-900">Class-wise Attendance Comparison</h2>
                <p className="text-xs text-slate-500">Percentage breakdown across classes</p>
              </CardHeader>
              <CardContent className="h-72">
                {(data?.charts.class_wise || []).length === 0 ? (
                  <div className="h-full flex items-center justify-center text-sm text-slate-400">
                    Start an attendance session to see class-wise comparison charts.
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data?.charts.class_wise || []}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="class_code" tick={{ fontSize: 11 }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="attendance_percentage" fill="#6366f1" radius={[8, 8, 0, 0]} name="Attendance %" />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>
          </div>

          {/* Activity Row */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <Card className="lg:col-span-2">
              <CardHeader className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Activity className="w-4 h-4 text-blue-600" />
                  <h2 className="font-semibold text-slate-900">Latest Attendance Records</h2>
                </div>
              </CardHeader>
              <CardContent className="p-0 overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="bg-slate-50 text-xs text-slate-500 uppercase">
                    <tr>
                      <th className="px-5 py-3 text-left">Student</th>
                      <th className="px-5 py-3 text-left">Class / Subject</th>
                      <th className="px-5 py-3 text-left">Status</th>
                      <th className="px-5 py-3 text-left">Method</th>
                      <th className="px-5 py-3 text-left">Time</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(data?.recent_activity.latest_attendance || []).length === 0 ? (
                      <tr>
                        <td colSpan={5} className="px-5 py-8 text-center text-slate-400">
                          No attendance logs recorded yet.
                        </td>
                      </tr>
                    ) : (
                      data?.recent_activity.latest_attendance.map((r) => (
                        <tr key={r.id} className="hover:bg-slate-50/60">
                          <td className="px-5 py-3">
                            <p className="font-medium text-slate-900">{r.student_name}</p>
                            <p className="text-xs text-slate-400">{r.roll_number}</p>
                          </td>
                          <td className="px-5 py-3">
                            <p className="text-slate-700">{r.class_name}</p>
                            <p className="text-xs text-slate-400">{r.subject_name}</p>
                          </td>
                          <td className="px-5 py-3">
                            <Badge
                              variant={
                                r.status === "Present"
                                  ? "success"
                                  : r.status === "Late"
                                  ? "warning"
                                  : r.status === "Excused"
                                  ? "info"
                                  : "danger"
                              }
                            >
                              {r.status}
                            </Badge>
                          </td>
                          <td className="px-5 py-3 text-xs text-slate-600">
                            {r.method}
                            {r.confidence_score != null && (
                              <span className="ml-1 text-slate-400">
                                ({(r.confidence_score * 100).toFixed(0)}%)
                              </span>
                            )}
                          </td>
                          <td className="px-5 py-3 text-xs text-slate-500">
                            {formatDateTime(r.attendance_time)}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </CardContent>
            </Card>

            <div className="space-y-6">
              <Card>
                <CardHeader>
                  <h2 className="font-semibold text-slate-900">Newly Registered Students</h2>
                </CardHeader>
                <CardContent className="space-y-3">
                  {(data?.recent_activity.new_students || []).map((s) => (
                    <div key={s.id} className="flex items-center justify-between py-1.5 border-b border-slate-100 last:border-0">
                      <div>
                        <p className="text-sm font-medium text-slate-900">{s.full_name}</p>
                        <p className="text-xs text-slate-400">{s.roll_number}</p>
                      </div>
                      <Badge variant={s.face_registered ? "success" : "warning"}>
                        {s.face_registered ? "Face Ready" : "Pending Face"}
                      </Badge>
                    </div>
                  ))}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <h2 className="font-semibold text-slate-900">Recent Sessions</h2>
                </CardHeader>
                <CardContent className="space-y-3">
                  {(data?.recent_activity.recent_sessions || []).length === 0 ? (
                    <p className="text-xs text-slate-400">No attendance sessions started yet.</p>
                  ) : (
                    data?.recent_activity.recent_sessions.map((sess) => (
                      <div key={sess.id} className="flex items-center justify-between py-1.5 border-b border-slate-100 last:border-0">
                        <div>
                          <p className="text-sm font-medium text-slate-900">{sess.session_name}</p>
                          <p className="text-xs text-slate-400">
                            {sess.class_name} • {sess.session_date}
                          </p>
                        </div>
                        <Badge variant={sess.status === "ACTIVE" ? "info" : "default"}>
                          {sess.status}
                        </Badge>
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>
            </div>
          </div>
        </div>
      )}
    </Layout>
  );
}
