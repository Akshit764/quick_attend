import React, { useEffect, useState } from "react";
import { Edit3, History, ClipboardList } from "lucide-react";
import { Layout } from "@/components/Layout";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  Input,
  Modal,
  Select,
} from "@/components/ui/primitives";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import type { AttendanceRecord, AuditLogItem, ClassRoom, Subject } from "@/types";

export function AttendanceRecordsPage() {
  const { user } = useAuth();
  const canCorrect = user?.role === "ADMIN" || user?.role === "TEACHER";

  const [tab, setTab] = useState<"records" | "audit">("records");
  const [records, setRecords] = useState<AttendanceRecord[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [classes, setClasses] = useState<ClassRoom[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);

  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [classId, setClassId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const [correcting, setCorrecting] = useState<AttendanceRecord | null>(null);
  const [newStatus, setNewStatus] = useState<"Present" | "Absent" | "Late" | "Excused">("Present");
  const [reason, setReason] = useState("");
  const [feedback, setFeedback] = useState<{ type: "success" | "danger"; msg: string } | null>(null);

  const loadRecords = async () => {
    const params = new URLSearchParams();
    if (startDate) params.set("start_date", startDate);
    if (endDate) params.set("end_date", endDate);
    if (classId) params.set("class_id", classId);
    if (subjectId) params.set("subject_id", subjectId);
    if (statusFilter) params.set("status", statusFilter);

    const data = await apiRequest<AttendanceRecord[]>(`/attendance?${params.toString()}`);
    setRecords(data);
  };

  const loadAudit = async () => {
    if (!canCorrect) return;
    const logs = await apiRequest<AuditLogItem[]>("/audit-logs?limit=100");
    setAuditLogs(logs);
  };

  useEffect(() => {
    Promise.all([
      apiRequest<ClassRoom[]>("/classes"),
      apiRequest<Subject[]>("/subjects"),
    ]).then(([cList, sList]) => {
      setClasses(cList);
      setSubjects(sList);
    });
    loadRecords();
    loadAudit();
  }, []);

  const openCorrect = (rec: AttendanceRecord) => {
    setCorrecting(rec);
    setNewStatus(rec.status);
    setReason("");
  };

  const handleCorrectSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!correcting) return;
    setFeedback(null);
    try {
      await apiRequest(`/attendance/${correcting.id}`, {
        method: "PUT",
        body: JSON.stringify({ status: newStatus, reason }),
      });
      setFeedback({
        type: "success",
        msg: `Updated ${correcting.student_name}'s attendance to ${newStatus} (audit logged).`,
      });
      setCorrecting(null);
      await Promise.all([loadRecords(), loadAudit()]);
    } catch (err) {
      setFeedback({ type: "danger", msg: err instanceof Error ? err.message : "Update failed" });
    }
  };

  return (
    <Layout title="Attendance Records & Audit Trail" subtitle="Inspect attendance history and authorized manual corrections">
      <div className="space-y-5">
        {feedback && <Alert variant={feedback.type}>{feedback.msg}</Alert>}

        {canCorrect && (
          <div className="flex gap-2">
            <Button variant={tab === "records" ? "primary" : "outline"} onClick={() => setTab("records")}>
              <ClipboardList className="w-4 h-4" /> Attendance Records
            </Button>
            <Button variant={tab === "audit" ? "primary" : "outline"} onClick={() => setTab("audit")}>
              <History className="w-4 h-4" /> Correction & Security Audit Log
            </Button>
          </div>
        )}

        {tab === "records" ? (
          <>
            <Card>
              <CardContent className="p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 items-end">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">From Date</label>
                  <Input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">To Date</label>
                  <Input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Class</label>
                  <Select value={classId} onChange={(e) => setClassId(e.target.value)}>
                    <option value="">All Classes</option>
                    {classes.map((c) => <option key={c.id} value={c.id}>{c.code}</option>)}
                  </Select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Subject</label>
                  <Select value={subjectId} onChange={(e) => setSubjectId(e.target.value)}>
                    <option value="">All Subjects</option>
                    {subjects.map((s) => <option key={s.id} value={s.id}>{s.code}</option>)}
                  </Select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Status</label>
                  <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
                    <option value="">All Statuses</option>
                    <option value="Present">Present</option>
                    <option value="Late">Late</option>
                    <option value="Absent">Absent</option>
                    <option value="Excused">Excused</option>
                  </Select>
                </div>
                <Button onClick={loadRecords}>Apply Filters</Button>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-0 overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="px-5 py-3 text-left">Student</th>
                      <th className="px-5 py-3 text-left">Class / Subject</th>
                      <th className="px-5 py-3 text-left">Date & Time</th>
                      <th className="px-5 py-3 text-left">Status</th>
                      <th className="px-5 py-3 text-left">Method / Verification</th>
                      <th className="px-5 py-3 text-left">Confidence</th>
                      {canCorrect && <th className="px-5 py-3 text-right">Action</th>}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {records.length === 0 ? (
                      <tr>
                        <td colSpan={7} className="px-5 py-10 text-center text-slate-400">
                          No attendance records match your filters.
                        </td>
                      </tr>
                    ) : (
                      records.map((r) => (
                        <tr key={r.id}>
                          <td className="px-5 py-3.5">
                            <p className="font-semibold text-slate-900">{r.student_name}</p>
                            <p className="text-xs text-slate-400">{r.roll_number}</p>
                          </td>
                          <td className="px-5 py-3.5">
                            <p className="text-slate-700">{r.class_name}</p>
                            <p className="text-xs text-slate-400">{r.subject_name}</p>
                          </td>
                          <td className="px-5 py-3.5 text-xs text-slate-600">
                            {formatDateTime(r.attendance_time)}
                          </td>
                          <td className="px-5 py-3.5">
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
                          <td className="px-5 py-3.5 text-xs text-slate-600">
                            <p>{r.recognition_method}</p>
                            <p className="text-slate-400">{r.verification_status}</p>
                          </td>
                          <td className="px-5 py-3.5 text-xs">
                            {r.confidence_score != null
                              ? `${(r.confidence_score * 100).toFixed(1)}%`
                              : "—"}
                          </td>
                          {canCorrect && (
                            <td className="px-5 py-3.5 text-right">
                              <Button size="sm" variant="outline" onClick={() => openCorrect(r)}>
                                <Edit3 className="w-3.5 h-3.5" /> Correct
                              </Button>
                            </td>
                          )}
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </CardContent>
            </Card>
          </>
        ) : (
          <Card>
            <CardContent className="p-0 overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-5 py-3 text-left">Timestamp</th>
                    <th className="px-5 py-3 text-left">Actor</th>
                    <th className="px-5 py-3 text-left">Action</th>
                    <th className="px-5 py-3 text-left">Resource</th>
                    <th className="px-5 py-3 text-left">Reason / Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {auditLogs.map((log) => (
                    <tr key={log.id}>
                      <td className="px-5 py-3 text-xs text-slate-500">{formatDateTime(log.created_at)}</td>
                      <td className="px-5 py-3 text-xs">
                        <p className="font-semibold text-slate-800">{log.actor_email || "system"}</p>
                        <p className="text-slate-400">{log.actor_role || "SYSTEM"}</p>
                      </td>
                      <td className="px-5 py-3"><Badge variant="purple">{log.action}</Badge></td>
                      <td className="px-5 py-3 text-xs text-slate-600">
                        {log.resource_type} #{log.resource_id || "—"}
                      </td>
                      <td className="px-5 py-3 text-xs text-slate-600">
                        {log.reason || JSON.stringify(log.after_state || {})}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
        )}

        <Modal
          open={Boolean(correcting)}
          onClose={() => setCorrecting(null)}
          title={`Correct Attendance: ${correcting?.student_name || ""}`}
        >
          <form onSubmit={handleCorrectSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">New Attendance Status</label>
              <Select
                value={newStatus}
                onChange={(e) => setNewStatus(e.target.value as "Present" | "Absent" | "Late" | "Excused")}
              >
                <option value="Present">Present</option>
                <option value="Late">Late</option>
                <option value="Excused">Excused</option>
                <option value="Absent">Absent</option>
              </Select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Mandatory Audit Reason *
              </label>
              <Input
                required
                minLength={3}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="Explain why this manual correction is being made..."
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setCorrecting(null)}>
                Cancel
              </Button>
              <Button type="submit">Save Audited Correction</Button>
            </div>
          </form>
        </Modal>
      </div>
    </Layout>
  );
}
