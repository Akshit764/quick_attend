import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Play,
  ShieldCheck,
  Square,
  UserCheck,
  Users,
} from "lucide-react";
import { Layout } from "@/components/Layout";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  Input,
  Select,
} from "@/components/ui/primitives";
import { apiRequest, WS_BASE_URL } from "@/lib/api";
import type {
  AttendanceSession,
  ClassRoom,
  DetectedFaceRecognition,
  FaceRecognizeResponse,
  Student,
  Subject,
} from "@/types";

export function LiveAttendancePage() {
  const [classes, setClasses] = useState<ClassRoom[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [enrolledStudents, setEnrolledStudents] = useState<Student[]>([]);

  const [selectedClassId, setSelectedClassId] = useState("");
  const [selectedSubjectId, setSelectedSubjectId] = useState("");
  const [sessionDate, setSessionDate] = useState(new Date().toISOString().slice(0, 10));
  const [sessionName, setSessionName] = useState("");

  const [activeSession, setActiveSession] = useState<AttendanceSession | null>(null);
  const [presentCount, setPresentCount] = useState(0);
  const [enrolledCount, setEnrolledCount] = useState(0);
  const [cameraActive, setCameraActive] = useState(false);
  const [scanning, setScanning] = useState(false);

  const [latestResults, setLatestResults] = useState<DetectedFaceRecognition[]>([]);
  const [livenessInfo, setLivenessInfo] = useState<FaceRecognizeResponse["liveness_details"]>(null);
  const [eventLog, setEventLog] = useState<
    Array<{ id: string; type: string; message: string; time: string; confidence?: number }>
  >([]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Manual fallback state
  const [manualStudentId, setManualStudentId] = useState("");
  const [manualStatus, setManualStatus] = useState<"Present" | "Late" | "Excused">("Present");
  const [manualMethod, setManualMethod] = useState<"MANUAL_TEACHER" | "NON_BIOMETRIC_PIN">("MANUAL_TEACHER");
  const [manualReason, setManualReason] = useState("");

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const overlayCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const scanTimerRef = useRef<number | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const isRecognizingRef = useRef(false);

  useEffect(() => {
    Promise.all([
      apiRequest<ClassRoom[]>("/classes"),
      apiRequest<Subject[]>("/subjects"),
    ]).then(([cList, sList]) => {
      setClasses(cList);
      setSubjects(sList);
      if (cList.length > 0) {
        setSelectedClassId(String(cList[0].id));
      }
    });

    return () => {
      cleanupRecognition();
    };
  }, []);

  const filteredSubjects = subjects.filter((s) => String(s.class_id) === selectedClassId);

  useEffect(() => {
    if (filteredSubjects.length > 0 && !filteredSubjects.some((s) => String(s.id) === selectedSubjectId)) {
      setSelectedSubjectId(String(filteredSubjects[0].id));
    }
    if (selectedClassId) {
      apiRequest<Student[]>(`/students?class_id=${selectedClassId}`).then((stList) => {
        setEnrolledStudents(stList);
        if (stList.length > 0) setManualStudentId(String(stList[0].id));
      });
    }
  }, [selectedClassId, subjects.length]);

  const cleanupRecognition = () => {
    if (scanTimerRef.current) {
      window.clearInterval(scanTimerRef.current);
      scanTimerRef.current = null;
    }
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    wsRef.current?.close();
    wsRef.current = null;
    setCameraActive(false);
    setScanning(false);
  };

  const pushLog = (type: string, message: string, confidence?: number) => {
    setEventLog((prev) => [
      {
        id: `${Date.now()}-${Math.random()}`,
        type,
        message,
        confidence,
        time: new Date().toLocaleTimeString(),
      },
      ...prev.slice(0, 29),
    ]);
  };

  const captureDataUrl = (): string | null => {
    const video = videoRef.current;
    if (!video || video.videoWidth === 0) return null;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;
    ctx.drawImage(video, 0, 0);
    return canvas.toDataURL("image/jpeg", 0.85);
  };

  const drawBoundingBoxes = (res: FaceRecognizeResponse) => {
    const canvas = overlayCanvasRef.current;
    const video = videoRef.current;
    if (!canvas || !video) return;
    canvas.width = video.clientWidth;
    canvas.height = video.clientHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    const scaleX = canvas.width / (res.image_width || 1);
    const scaleY = canvas.height / (res.image_height || 1);

    for (const face of res.results) {
      const [top, right, bottom, left] = face.box;
      const x = left * scaleX;
      const y = top * scaleY;
      const w = (right - left) * scaleX;
      const h = (bottom - top) * scaleY;

      const color =
        face.recognition_status === "MARKED"
          ? "#10b981"
          : face.recognition_status === "DUPLICATE"
          ? "#3b82f6"
          : face.recognition_status === "LIVENESS_FAILED"
          ? "#f59e0b"
          : "#ef4444";

      ctx.strokeStyle = color;
      ctx.lineWidth = 3;
      ctx.strokeRect(x, y, w, h);

      const label = face.student_name
        ? `${face.student_name} (${(face.confidence * 100).toFixed(0)}%)`
        : face.recognition_status;
      ctx.fillStyle = color;
      ctx.fillRect(x, Math.max(0, y - 24), Math.max(w, 160), 24);
      ctx.fillStyle = "#ffffff";
      ctx.font = "bold 12px Inter, sans-serif";
      ctx.fillText(label, x + 6, Math.max(16, y - 7));
    }
  };

  const runRecognitionCycle = async (sessionId: number) => {
    if (isRecognizingRef.current) return;
    const f1 = captureDataUrl();
    if (!f1) return;
    isRecognizingRef.current = true;
    try {
      // Buffer 2 more frames spaced 180ms apart for temporal liveness micro-motion check
      await new Promise((r) => setTimeout(r, 180));
      const f2 = captureDataUrl();
      await new Promise((r) => setTimeout(r, 180));
      const f3 = captureDataUrl();
      const livenessFrames = [f1, f2].filter((x): x is string => Boolean(x));
      const mainFrame = f3 || f1;

      const res = await apiRequest<FaceRecognizeResponse>("/face/recognize", {
        method: "POST",
        body: JSON.stringify({
          session_id: sessionId,
          image_base64: mainFrame,
          liveness_frames_base64: livenessFrames,
        }),
      });

      setPresentCount(res.present_count);
      setEnrolledCount(res.enrolled_count);
      setLatestResults(res.results);
      setLivenessInfo(res.liveness_details);
      drawBoundingBoxes(res);

      for (const r of res.results) {
        if (r.recognition_status === "MARKED") {
          pushLog("MARKED", r.message, r.confidence);
        } else if (r.recognition_status === "DUPLICATE") {
          pushLog("DUPLICATE", r.message, r.confidence);
        } else if (r.recognition_status === "UNKNOWN" || r.recognition_status === "LOW_CONFIDENCE") {
          pushLog("UNKNOWN", r.message, r.confidence);
        } else if (r.recognition_status === "LIVENESS_FAILED") {
          pushLog("LIVENESS_FAILED", r.message, r.confidence);
        } else if (r.recognition_status === "NOT_ENROLLED") {
          pushLog("NOT_ENROLLED", r.message, r.confidence);
        }
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Recognition error");
    } finally {
      isRecognizingRef.current = false;
    }
  };

  const handleStartAttendance = async () => {
    if (!selectedClassId || !selectedSubjectId) {
      setErrorMsg("Please select both a Class and Subject.");
      return;
    }
    setErrorMsg(null);
    try {
      const sess = await apiRequest<AttendanceSession>("/attendance/start", {
        method: "POST",
        body: JSON.stringify({
          class_id: Number(selectedClassId),
          subject_id: Number(selectedSubjectId),
          session_date: sessionDate,
          session_name: sessionName || undefined,
        }),
      });
      setActiveSession(sess);
      setPresentCount(sess.present_count);
      setEnrolledCount(sess.total_enrolled);
      setEventLog([]);
      pushLog("INFO", `Session "${sess.session_name}" started.`);

      // Connect WebSocket for live session feed
      try {
        const ws = new WebSocket(`${WS_BASE_URL}/ws/attendance/${sess.id}`);
        ws.onmessage = (ev) => {
          const msg = JSON.parse(ev.data);
          if (msg.present_count !== undefined) {
            setPresentCount(msg.present_count);
          }
        };
        wsRef.current = ws;
      } catch {
        // fallback cleanly to REST polling updates
      }

      // Open browser webcam
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
      setCameraActive(true);
      setScanning(true);

      scanTimerRef.current = window.setInterval(() => {
        runRecognitionCycle(sess.id);
      }, 2200);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not start attendance session or webcam");
    }
  };

  const handleEndSession = async () => {
    if (!activeSession) return;
    cleanupRecognition();
    try {
      const ended = await apiRequest<AttendanceSession>(
        `/attendance/${activeSession.id}/end?mark_remaining_absent=true`,
        { method: "POST" }
      );
      setActiveSession(ended);
      pushLog("INFO", `Session ended. Remaining unmarked students marked Absent.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to end session");
    }
  };

  const handleManualFallback = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeSession || !manualStudentId) return;
    setErrorMsg(null);
    try {
      const rec = await apiRequest<{ student_name: string; roll_number: string; status: string }>(
        "/attendance/mark",
        {
          method: "POST",
          body: JSON.stringify({
            session_id: activeSession.id,
            student_id: Number(manualStudentId),
            status: manualStatus,
            recognition_method: manualMethod,
            reason: manualReason || "Teacher manual fallback verification",
          }),
        }
      );
      setPresentCount((c) => (manualStatus === "Present" || manualStatus === "Late" ? c + 1 : c));
      pushLog("MARKED", `Manual fallback: ${rec.student_name} (${rec.roll_number}) marked ${rec.status}`);
      setManualReason("");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Manual mark failed");
    }
  };

  const primaryFace = latestResults[0];

  return (
    <Layout
      title="Live Face Recognition Attendance"
      subtitle="Real-time webcam detection, liveness anti-spoofing, and automatic attendance marking"
    >
      <div className="space-y-6">
        {errorMsg && <Alert variant="danger">{errorMsg}</Alert>}

        {/* Session Setup Bar */}
        <Card>
          <CardContent className="p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Class</label>
              <Select
                disabled={Boolean(activeSession && activeSession.status === "ACTIVE")}
                value={selectedClassId}
                onChange={(e) => setSelectedClassId(e.target.value)}
              >
                {classes.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.code} — {c.name}
                  </option>
                ))}
              </Select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Subject</label>
              <Select
                disabled={Boolean(activeSession && activeSession.status === "ACTIVE")}
                value={selectedSubjectId}
                onChange={(e) => setSelectedSubjectId(e.target.value)}
              >
                {filteredSubjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.code} — {s.name}
                  </option>
                ))}
              </Select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Date</label>
              <Input
                type="date"
                disabled={Boolean(activeSession && activeSession.status === "ACTIVE")}
                value={sessionDate}
                onChange={(e) => setSessionDate(e.target.value)}
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Session Label</label>
              <Input
                disabled={Boolean(activeSession && activeSession.status === "ACTIVE")}
                value={sessionName}
                onChange={(e) => setSessionName(e.target.value)}
                placeholder="Morning Lecture"
              />
            </div>

            <div>
              {!activeSession || activeSession.status !== "ACTIVE" ? (
                <Button onClick={handleStartAttendance} className="w-full py-2.5">
                  <Play className="w-4 h-4" /> START ATTENDANCE
                </Button>
              ) : (
                <Button variant="danger" onClick={handleEndSession} className="w-full py-2.5">
                  <Square className="w-4 h-4" /> End Session
                </Button>
              )}
            </div>
          </CardContent>
        </Card>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Webcam Stream & Bounding Boxes */}
          <Card className="lg:col-span-7">
            <CardHeader className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Camera className="w-4 h-4 text-blue-600" />
                <h2 className="font-semibold text-slate-900">Live Recognition Feed</h2>
              </div>
              <div className="flex items-center gap-2">
                {scanning && (
                  <Badge variant="success">
                    <span className="h-2 w-2 rounded-full bg-emerald-500 animate-ping" />
                    Scanning Active
                  </Badge>
                )}
                <Badge variant="info">
                  <Users className="w-3 h-3" />
                  Present: {presentCount} / {enrolledCount}
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="relative aspect-video rounded-2xl bg-slate-950 overflow-hidden flex items-center justify-center">
                <video
                  ref={videoRef}
                  autoPlay
                  playsInline
                  muted
                  className={`w-full h-full object-cover ${cameraActive ? "block" : "hidden"}`}
                />
                <canvas
                  ref={overlayCanvasRef}
                  className="absolute inset-0 w-full h-full pointer-events-none"
                />
                {!cameraActive && (
                  <div className="text-center text-slate-400 space-y-2 p-6">
                    <Camera className="w-12 h-12 mx-auto opacity-50" />
                    <p className="text-sm font-medium">
                      Select class, subject, and click START ATTENDANCE to launch webcam recognition
                    </p>
                  </div>
                )}
              </div>

              {/* Recognition Status Banner */}
              {primaryFace && (
                <div
                  className={`p-4 rounded-xl border flex flex-wrap items-center justify-between gap-3 ${
                    primaryFace.recognition_status === "MARKED"
                      ? "bg-emerald-50 border-emerald-200 text-emerald-900"
                      : primaryFace.recognition_status === "DUPLICATE"
                      ? "bg-blue-50 border-blue-200 text-blue-900"
                      : primaryFace.recognition_status === "LIVENESS_FAILED"
                      ? "bg-amber-50 border-amber-200 text-amber-900"
                      : "bg-rose-50 border-rose-200 text-rose-900"
                  }`}
                >
                  <div className="flex items-center gap-3">
                    {primaryFace.recognition_status === "MARKED" ? (
                      <CheckCircle2 className="w-6 h-6 text-emerald-600" />
                    ) : (
                      <AlertTriangle className="w-6 h-6" />
                    )}
                    <div>
                      <p className="font-bold text-sm">
                        {primaryFace.student_name
                          ? `${primaryFace.student_name} (${primaryFace.roll_number})`
                          : primaryFace.recognition_status}
                      </p>
                      <p className="text-xs opacity-90">{primaryFace.message}</p>
                    </div>
                  </div>
                  <div className="text-right text-xs space-y-0.5">
                    <p>
                      Confidence: <strong>{(primaryFace.confidence * 100).toFixed(1)}%</strong>
                    </p>
                    <p>
                      Liveness:{" "}
                      <strong>
                        {primaryFace.liveness_passed ? "PASSED" : "FAILED"} (
                        {(primaryFace.liveness_score * 100).toFixed(0)}%)
                      </strong>
                    </p>
                  </div>
                </div>
              )}

              {livenessInfo && (
                <div className="grid grid-cols-3 gap-2 text-xs bg-slate-50 p-3 rounded-xl border border-slate-200">
                  <div>
                    <span className="text-slate-500">Texture Score:</span>{" "}
                    <strong>{(livenessInfo.texture_score * 100).toFixed(0)}%</strong>
                  </div>
                  <div>
                    <span className="text-slate-500">Chroma Score:</span>{" "}
                    <strong>{(livenessInfo.color_score * 100).toFixed(0)}%</strong>
                  </div>
                  <div>
                    <span className="text-slate-500">Motion / Blink:</span>{" "}
                    <strong>{(livenessInfo.motion_score * 100).toFixed(0)}%</strong>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Right: Live Event Log & Manual Fallback */}
          <div className="lg:col-span-5 space-y-6">
            <Card>
              <CardHeader className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-purple-600" />
                  <h2 className="font-semibold text-slate-900">Recognition Event Feed</h2>
                </div>
                {activeSession && (
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={!cameraActive || activeSession.status !== "ACTIVE"}
                    onClick={() => runRecognitionCycle(activeSession.id)}
                  >
                    Scan Now
                  </Button>
                )}
              </CardHeader>
              <CardContent className="max-h-72 overflow-y-auto space-y-2">
                {eventLog.length === 0 ? (
                  <p className="text-xs text-slate-400 text-center py-6">
                    Recognition events, unknown face alerts, and duplicate warnings will appear here live.
                  </p>
                ) : (
                  eventLog.map((ev) => (
                    <div
                      key={ev.id}
                      className="flex items-start justify-between gap-2 p-2.5 rounded-xl bg-slate-50 border border-slate-100 text-xs"
                    >
                      <div>
                        <Badge
                          variant={
                            ev.type === "MARKED"
                              ? "success"
                              : ev.type === "DUPLICATE"
                              ? "info"
                              : ev.type === "LIVENESS_FAILED"
                              ? "warning"
                              : ev.type === "INFO"
                              ? "purple"
                              : "danger"
                          }
                          className="mb-1"
                        >
                          {ev.type}
                        </Badge>
                        <p className="text-slate-700">{ev.message}</p>
                      </div>
                      <span className="text-[11px] text-slate-400 shrink-0">{ev.time}</span>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <UserCheck className="w-4 h-4 text-blue-600" />
                  <h2 className="font-semibold text-slate-900">Teacher Verification Fallback</h2>
                </div>
                <p className="text-xs text-slate-500">
                  Authorized non-biometric / manual fallback with audit log
                </p>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleManualFallback} className="space-y-3">
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">Student</label>
                    <Select
                      value={manualStudentId}
                      onChange={(e) => setManualStudentId(e.target.value)}
                      disabled={!activeSession || activeSession.status !== "ACTIVE"}
                    >
                      {enrolledStudents.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.roll_number} — {s.full_name}
                        </option>
                      ))}
                    </Select>
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="block text-xs font-semibold text-slate-600 mb-1">Status</label>
                      <Select
                        value={manualStatus}
                        onChange={(e) => setManualStatus(e.target.value as "Present" | "Late" | "Excused")}
                      >
                        <option value="Present">Present</option>
                        <option value="Late">Late</option>
                        <option value="Excused">Excused</option>
                      </Select>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-600 mb-1">Method</label>
                      <Select
                        value={manualMethod}
                        onChange={(e) =>
                          setManualMethod(e.target.value as "MANUAL_TEACHER" | "NON_BIOMETRIC_PIN")
                        }
                      >
                        <option value="MANUAL_TEACHER">Manual Teacher</option>
                        <option value="NON_BIOMETRIC_PIN">Non-Biometric Opt-Out</option>
                      </Select>
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">Reason / Note</label>
                    <Input
                      value={manualReason}
                      onChange={(e) => setManualReason(e.target.value)}
                      placeholder="e.g., Camera occlusion / biometric opt-out"
                    />
                  </div>
                  <Button
                    type="submit"
                    variant="secondary"
                    disabled={!activeSession || activeSession.status !== "ACTIVE" || !manualStudentId}
                    className="w-full"
                  >
                    Mark Manually (Audited)
                  </Button>
                </form>
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </Layout>
  );
}
