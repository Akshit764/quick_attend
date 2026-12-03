import React, { useEffect, useState } from "react";
import { CheckCircle2, Mail, Phone, ScanFace, School } from "lucide-react";
import { Layout } from "@/components/Layout";
import { Badge, Card, CardContent, CardHeader } from "@/components/ui/primitives";
import { apiRequest, BACKEND_ORIGIN } from "@/lib/api";

interface StudentDash {
  student: {
    id: number;
    full_name: string;
    roll_number: string;
    email: string;
    phone?: string | null;
    department_name?: string | null;
    course_name?: string | null;
    semester: number;
    section: string;
    face_registered: boolean;
    biometric_consent_given: boolean;
    profile_picture_url?: string | null;
  };
  enrolled_classes: Array<{
    id: number;
    name: string;
    code: string;
    semester: number;
    section: string;
  }>;
  summary: {
    total_records: number;
    present: number;
    late: number;
    absent: number;
    excused: number;
    attendance_percentage: number;
  };
  subject_wise: Array<{
    subject_id: number;
    subject_name: string;
    subject_code: string;
    total: number;
    present: number;
    late: number;
    absent: number;
    attendance_percentage: number;
  }>;
  history: Array<{
    id: number;
    date: string;
    time: string;
    class_name: string;
    subject_name: string;
    session_name: string;
    status: string;
    recognition_method: string;
  }>;
}

export function StudentDashboardPage() {
  const [data, setData] = useState<StudentDash | null>(null);

  useEffect(() => {
    apiRequest<StudentDash>("/dashboard/student").then(setData);
  }, []);

  const st = data?.student;
  const sum = data?.summary;

  return (
    <Layout
      title="Student Portal"
      subtitle="Your personal profile, enrolled classes, and verified attendance history"
    >
      <div className="space-y-6">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <Card className="lg:col-span-1">
            <CardContent className="p-6 space-y-4">
              <div className="flex items-center gap-4">
                {st?.profile_picture_url ? (
                  <img
                    src={`${BACKEND_ORIGIN}${st.profile_picture_url}`}
                    alt={st.full_name}
                    className="h-16 w-16 rounded-2xl object-cover border border-slate-200"
                  />
                ) : (
                  <div className="h-16 w-16 rounded-2xl bg-gradient-to-br from-blue-600 to-purple-600 text-white flex items-center justify-center text-xl font-bold">
                    {st?.full_name?.slice(0, 2).toUpperCase() || "ST"}
                  </div>
                )}
                <div>
                  <h2 className="text-lg font-bold text-slate-900">{st?.full_name}</h2>
                  <p className="text-sm font-medium text-blue-600">{st?.roll_number}</p>
                </div>
              </div>

              <div className="space-y-2 text-sm text-slate-600 pt-2 border-t border-slate-100">
                <p className="flex items-center gap-2">
                  <Mail className="w-4 h-4 text-slate-400" /> {st?.email}
                </p>
                {st?.phone && (
                  <p className="flex items-center gap-2">
                    <Phone className="w-4 h-4 text-slate-400" /> {st.phone}
                  </p>
                )}
                <p className="flex items-center gap-2">
                  <School className="w-4 h-4 text-slate-400" />
                  {st?.department_name || "General"} • Sem {st?.semester} • Sec {st?.section}
                </p>
              </div>

              <div className="flex flex-wrap gap-2 pt-2">
                <Badge variant={st?.face_registered ? "success" : "warning"}>
                  <ScanFace className="w-3 h-3" />
                  {st?.face_registered ? "Face Biometric Registered" : "Face Not Registered"}
                </Badge>
                <Badge variant={st?.biometric_consent_given ? "info" : "default"}>
                  <CheckCircle2 className="w-3 h-3" />
                  {st?.biometric_consent_given ? "Consent Granted" : "Consent Pending"}
                </Badge>
              </div>
            </CardContent>
          </Card>

          <Card className="lg:col-span-2">
            <CardHeader>
              <h3 className="font-semibold text-slate-900">Attendance Summary & Enrolled Classes</h3>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                <div className="p-4 rounded-xl bg-blue-50 border border-blue-100">
                  <p className="text-xs font-semibold text-blue-700">Overall %</p>
                  <p className="text-2xl font-bold text-blue-900 mt-1">
                    {sum?.attendance_percentage ?? 0}%
                  </p>
                </div>
                <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-100">
                  <p className="text-xs font-semibold text-emerald-700">Present</p>
                  <p className="text-2xl font-bold text-emerald-900 mt-1">
                    {(sum?.present ?? 0) + (sum?.late ?? 0)}
                  </p>
                </div>
                <div className="p-4 rounded-xl bg-rose-50 border border-rose-100">
                  <p className="text-xs font-semibold text-rose-700">Absent</p>
                  <p className="text-2xl font-bold text-rose-900 mt-1">{sum?.absent ?? 0}</p>
                </div>
                <div className="p-4 rounded-xl bg-slate-100">
                  <p className="text-xs font-semibold text-slate-600">Total Sessions</p>
                  <p className="text-2xl font-bold text-slate-900 mt-1">
                    {sum?.total_records ?? 0}
                  </p>
                </div>
              </div>

              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                  Enrolled Classes
                </p>
                <div className="flex flex-wrap gap-2">
                  {(data?.enrolled_classes || []).map((c) => (
                    <Badge key={c.id} variant="purple">
                      {c.code} — {c.name}
                    </Badge>
                  ))}
                </div>
              </div>

              {(data?.subject_wise || []).length > 0 && (
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                    Subject-wise Attendance
                  </p>
                  <div className="space-y-2">
                    {data?.subject_wise.map((sub) => (
                      <div key={sub.subject_id} className="space-y-1">
                        <div className="flex justify-between text-xs font-medium">
                          <span>
                            {sub.subject_code} — {sub.subject_name}
                          </span>
                          <span>{sub.attendance_percentage}%</span>
                        </div>
                        <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                          <div
                            className="h-full bg-gradient-to-r from-blue-500 to-purple-600 rounded-full"
                            style={{ width: `${Math.min(100, sub.attendance_percentage)}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <h3 className="font-semibold text-slate-900">Attendance History</h3>
          </CardHeader>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-xs text-slate-500 uppercase">
                <tr>
                  <th className="px-5 py-3 text-left">Date</th>
                  <th className="px-5 py-3 text-left">Time</th>
                  <th className="px-5 py-3 text-left">Class</th>
                  <th className="px-5 py-3 text-left">Subject</th>
                  <th className="px-5 py-3 text-left">Session</th>
                  <th className="px-5 py-3 text-left">Status</th>
                  <th className="px-5 py-3 text-left">Method</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(data?.history || []).length === 0 ? (
                  <tr>
                    <td colSpan={7} className="px-5 py-8 text-center text-slate-400">
                      No attendance records available yet.
                    </td>
                  </tr>
                ) : (
                  data?.history.map((h) => (
                    <tr key={h.id}>
                      <td className="px-5 py-3">{h.date}</td>
                      <td className="px-5 py-3 text-slate-500">{h.time}</td>
                      <td className="px-5 py-3">{h.class_name}</td>
                      <td className="px-5 py-3">{h.subject_name}</td>
                      <td className="px-5 py-3 text-slate-600">{h.session_name}</td>
                      <td className="px-5 py-3">
                        <Badge
                          variant={
                            h.status === "Present"
                              ? "success"
                              : h.status === "Late"
                              ? "warning"
                              : "danger"
                          }
                        >
                          {h.status}
                        </Badge>
                      </td>
                      <td className="px-5 py-3 text-xs text-slate-500">{h.recognition_method}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
}
