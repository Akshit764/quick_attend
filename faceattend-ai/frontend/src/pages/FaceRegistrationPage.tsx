import React, { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Camera, CheckCircle2, RefreshCw, ShieldAlert, Trash2, Upload, VideoOff } from "lucide-react";
import { Layout } from "@/components/Layout";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  Select,
} from "@/components/ui/primitives";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
import type { Student } from "@/types";

interface CapturedSample {
  id: string;
  angle_label: "front" | "left" | "right";
  image_base64: string;
  quality_score?: number;
}

export function FaceRegistrationPage() {
  const { user } = useAuth();
  const [searchParams] = useSearchParams();
  const initialStudentId = searchParams.get("studentId") || "";

  const [students, setStudents] = useState<Student[]>([]);
  const [selectedStudentId, setSelectedStudentId] = useState(initialStudentId);
  const [consentGiven, setConsentGiven] = useState(false);
  const [reEnroll, setReEnroll] = useState(false);
  const [samples, setSamples] = useState<CapturedSample[]>([]);
  const [cameraOn, setCameraOn] = useState(false);
  const [qualityStatus, setQualityStatus] = useState<{
    valid: boolean;
    face_count: number;
    quality_score: number;
    issues: string[];
  } | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "danger" | "warning"; msg: string } | null>(null);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const loadStudents = async () => {
    const list = await apiRequest<Student[]>("/students");
    setStudents(list);
    if (!selectedStudentId && list.length > 0) {
      setSelectedStudentId(String(list[0].id));
    }
  };

  useEffect(() => {
    loadStudents();
    return () => stopCamera();
  }, []);

  const selectedStudent = students.find((s) => String(s.id) === selectedStudentId);

  useEffect(() => {
    if (selectedStudent) {
      setReEnroll(selectedStudent.face_registered);
      setConsentGiven(selectedStudent.biometric_consent_given);
    }
  }, [selectedStudentId, students.length]);

  const startCamera = async () => {
    setFeedback(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
      setCameraOn(true);
    } catch (err) {
      setFeedback({
        type: "danger",
        msg: "Unable to access webcam. Grant camera permissions or upload face photos manually below.",
      });
    }
  };

  const stopCamera = () => {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    setCameraOn(false);
    setQualityStatus(null);
  };

  const captureFrameBase64 = (): string | null => {
    const video = videoRef.current;
    if (!video || video.videoWidth === 0) return null;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;
    ctx.drawImage(video, 0, 0);
    return canvas.toDataURL("image/jpeg", 0.9);
  };

  const checkLiveQuality = async (): Promise<string | null> => {
    const frame = captureFrameBase64();
    if (!frame) return null;
    try {
      const res = await apiRequest<{
        valid: boolean;
        face_count: number;
        quality_score: number;
        issues: string[];
      }>("/face/quality-check", {
        method: "POST",
        body: JSON.stringify({ image_base64: frame }),
      });
      setQualityStatus(res);
      return res.valid ? frame : null;
    } catch {
      return null;
    }
  };

  const captureAngle = async (angle: "front" | "left" | "right") => {
    setFeedback(null);
    const frame = captureFrameBase64();
    if (!frame) {
      setFeedback({ type: "danger", msg: "Start the webcam before capturing frames." });
      return;
    }
    try {
      const qRes = await apiRequest<{
        valid: boolean;
        face_count: number;
        quality_score: number;
        issues: string[];
      }>("/face/quality-check", {
        method: "POST",
        body: JSON.stringify({ image_base64: frame }),
      });
      setQualityStatus(qRes);
      if (qRes.face_count !== 1 || !qRes.valid) {
        setFeedback({
          type: "warning",
          msg: qRes.issues.join("; ") || "Face quality check failed. Adjust lighting and center your face.",
        });
        return;
      }
      setSamples((prev) => [
        ...prev.filter((s) => s.angle_label !== angle),
        {
          id: `${angle}-${Date.now()}`,
          angle_label: angle,
          image_base64: frame,
          quality_score: qRes.quality_score,
        },
      ]);
      setFeedback({ type: "success", msg: `Captured ${angle} angle (quality ${(qRes.quality_score * 100).toFixed(0)}%).` });
    } catch (err) {
      setFeedback({ type: "danger", msg: err instanceof Error ? err.message : "Quality check failed" });
    }
  };

  const handleFileUpload = (angle: "front" | "left" | "right", e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = String(reader.result || "");
      setSamples((prev) => [
        ...prev.filter((s) => s.angle_label !== angle),
        { id: `${angle}-${Date.now()}`, angle_label: angle, image_base64: dataUrl },
      ]);
    };
    reader.readAsDataURL(file);
  };

  const handleEnrollSubmit = async () => {
    if (!selectedStudentId) return;
    if (!consentGiven) {
      setFeedback({ type: "danger", msg: "Informed biometric consent must be checked before enrolling." });
      return;
    }
    if (samples.length === 0) {
      setFeedback({ type: "danger", msg: "Capture or upload at least one face image." });
      return;
    }

    setSubmitting(true);
    setFeedback(null);
    try {
      const res = await apiRequest<{
        embeddings_stored: number;
        average_quality: number;
        message: string;
      }>("/face/register", {
        method: "POST",
        body: JSON.stringify({
          student_id: Number(selectedStudentId),
          consent_given: consentGiven,
          re_enroll: reEnroll,
          images: samples.map((s) => ({
            angle_label: s.angle_label,
            image_base64: s.image_base64,
          })),
        }),
      });
      setFeedback({ type: "success", msg: res.message });
      setSamples([]);
      await loadStudents();
    } catch (err) {
      setFeedback({ type: "danger", msg: err instanceof Error ? err.message : "Enrollment failed" });
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteBiometrics = async () => {
    if (!selectedStudent) return;
    if (!window.confirm(`Delete all stored face embeddings for ${selectedStudent.full_name}?`)) return;
    try {
      const res = await apiRequest<{ message: string }>(`/face/${selectedStudent.id}`, {
        method: "DELETE",
      });
      setFeedback({ type: "success", msg: res.message });
      await loadStudents();
    } catch (err) {
      setFeedback({ type: "danger", msg: err instanceof Error ? err.message : "Deletion failed" });
    }
  };

  return (
    <Layout
      title="Biometric Face Registration"
      subtitle="Capture multi-angle face samples, verify quality, and store encrypted 128-D embeddings"
    >
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Webcam & Controls */}
        <Card className="lg:col-span-7">
          <CardHeader className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-semibold text-slate-900">Live Camera Preview</h2>
              <p className="text-xs text-slate-500">
                Capture Front, Slight Left, and Slight Right angles for highest accuracy
              </p>
            </div>
            <div className="flex gap-2">
              {!cameraOn ? (
                <Button onClick={startCamera}>
                  <Camera className="w-4 h-4" /> Open Webcam
                </Button>
              ) : (
                <>
                  <Button variant="outline" onClick={checkLiveQuality}>
                    <RefreshCw className="w-4 h-4" /> Check Quality
                  </Button>
                  <Button variant="danger" onClick={stopCamera}>
                    <VideoOff className="w-4 h-4" /> Stop
                  </Button>
                </>
              )}
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="relative aspect-video rounded-2xl bg-slate-900 overflow-hidden flex items-center justify-center">
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className={`w-full h-full object-cover ${cameraOn ? "block" : "hidden"}`}
              />
              {!cameraOn && (
                <div className="text-center text-slate-400 space-y-2 p-6">
                  <Camera className="w-10 h-10 mx-auto opacity-60" />
                  <p className="text-sm">Click "Open Webcam" to begin live face capture</p>
                </div>
              )}

              {qualityStatus && (
                <div className="absolute bottom-3 left-3 right-3 flex items-center justify-between bg-slate-950/80 backdrop-blur text-white px-4 py-2 rounded-xl text-xs">
                  <span>
                    Faces: <strong>{qualityStatus.face_count}</strong> • Quality:{" "}
                    <strong>{(qualityStatus.quality_score * 100).toFixed(0)}%</strong>
                  </span>
                  <Badge variant={qualityStatus.valid ? "success" : "warning"}>
                    {qualityStatus.valid ? "Ready to Capture" : qualityStatus.issues[0] || "Adjust Pose"}
                  </Badge>
                </div>
              )}
            </div>

            <div className="grid grid-cols-3 gap-3">
              {(["front", "left", "right"] as const).map((angle) => {
                const captured = samples.find((s) => s.angle_label === angle);
                return (
                  <div key={angle} className="space-y-2">
                    <Button
                      type="button"
                      variant={captured ? "secondary" : "outline"}
                      className="w-full capitalize"
                      onClick={() => captureAngle(angle)}
                      disabled={!cameraOn}
                    >
                      <Camera className="w-3.5 h-3.5" />
                      {captured ? `${angle} ✓` : `Capture ${angle}`}
                    </Button>
                    <label className="flex items-center justify-center gap-1 text-[11px] text-slate-500 hover:text-blue-600 cursor-pointer">
                      <Upload className="w-3 h-3" /> Upload {angle}
                      <input
                        type="file"
                        accept="image/*"
                        className="hidden"
                        onChange={(e) => handleFileUpload(angle, e)}
                      />
                    </label>
                  </div>
                );
              })}
            </div>

            {samples.length > 0 && (
              <div className="grid grid-cols-3 gap-3 pt-2">
                {samples.map((s) => (
                  <div key={s.id} className="relative rounded-xl overflow-hidden border border-slate-200">
                    <img src={s.image_base64} alt={s.angle_label} className="w-full h-24 object-cover" />
                    <div className="px-2 py-1 bg-white flex items-center justify-between text-[11px]">
                      <span className="capitalize font-semibold">{s.angle_label}</span>
                      <button
                        type="button"
                        onClick={() => setSamples((prev) => prev.filter((x) => x.id !== s.id))}
                        className="text-rose-600 font-semibold"
                      >
                        Remove
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Right: Student Selection, Consent & Submit */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <h2 className="font-semibold text-slate-900">Enrollment Details & Consent</h2>
          </CardHeader>
          <CardContent className="space-y-4">
            {feedback && <Alert variant={feedback.type}>{feedback.msg}</Alert>}

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1.5">Select Student</label>
              <Select
                value={selectedStudentId}
                onChange={(e) => setSelectedStudentId(e.target.value)}
              >
                {students.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.roll_number} — {s.full_name} {s.face_registered ? "(Enrolled)" : "(Pending)"}
                  </option>
                ))}
              </Select>
            </div>

            {selectedStudent && (
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-900 text-sm">
                    {selectedStudent.full_name}
                  </span>
                  <Badge variant={selectedStudent.face_registered ? "success" : "warning"}>
                    {selectedStudent.face_registered
                      ? `${selectedStudent.embedding_count} Embedding(s)`
                      : "Not Registered"}
                  </Badge>
                </div>
                <p className="text-slate-500">
                  Roll: {selectedStudent.roll_number} • Sem {selectedStudent.semester} Sec {selectedStudent.section}
                </p>
              </div>
            )}

            <label className="flex items-start gap-2.5 p-3.5 rounded-xl bg-blue-50/70 border border-blue-200 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={consentGiven}
                onChange={(e) => setConsentGiven(e.target.checked)}
                className="mt-0.5"
              />
              <span>
                <strong>Informed Biometric Consent:</strong> I confirm the student has consented to storing encrypted numerical face embeddings for automated attendance. Raw images are discarded unless explicitly enabled in system policy.
              </span>
            </label>

            {selectedStudent?.face_registered && (
              <label className="flex items-center gap-2 text-xs text-slate-700">
                <input
                  type="checkbox"
                  checked={reEnroll}
                  onChange={(e) => setReEnroll(e.target.checked)}
                />
                <span>Authorized Re-enrollment (replace existing face embeddings)</span>
              </label>
            )}

            <Button
              onClick={handleEnrollSubmit}
              disabled={submitting || samples.length === 0 || !consentGiven}
              className="w-full py-2.5"
            >
              <CheckCircle2 className="w-4 h-4" />
              {submitting ? "Encrypting & Saving Embeddings..." : `Save Face Registration (${samples.length} sample${samples.length === 1 ? "" : "s"})`}
            </Button>

            {user?.role === "ADMIN" && selectedStudent?.face_registered && (
              <Button
                variant="outline"
                onClick={handleDeleteBiometrics}
                className="w-full text-rose-600 border-rose-200 hover:bg-rose-50"
              >
                <Trash2 className="w-4 h-4" /> Delete Student Biometric Data
              </Button>
            )}

            <div className="flex items-start gap-2 text-xs text-slate-500 pt-2 border-t border-slate-100">
              <ShieldAlert className="w-4 h-4 text-purple-600 shrink-0 mt-0.5" />
              <p>
                Embeddings are AES/Fernet-encrypted at rest and never exposed via public APIs. Non-biometric teacher fallback remains available for students who opt out.
              </p>
            </div>
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
}
