import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Edit2, Plus, ScanFace, Search, Trash2, Upload } from "lucide-react";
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
import { apiRequest, BACKEND_ORIGIN } from "@/lib/api";
import type { ClassRoom, Course, Department, Student } from "@/types";

export function StudentsPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const isAdmin = user?.role === "ADMIN";

  const [students, setStudents] = useState<Student[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [courses, setCourses] = useState<Course[]>([]);
  const [classes, setClasses] = useState<ClassRoom[]>([]);

  const [search, setSearch] = useState("");
  const [filterDept, setFilterDept] = useState("");
  const [filterFace, setFilterFace] = useState("");
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState<{ type: "success" | "danger"; msg: string } | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Student | null>(null);
  const [form, setForm] = useState({
    full_name: "",
    roll_number: "",
    email: "",
    password: "Student@123",
    phone: "",
    department_id: "",
    course_id: "",
    semester: 1,
    section: "A",
    profile_picture_base64: "",
    class_ids: [] as number[],
    biometric_consent_given: false,
  });

  const loadAll = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (search) params.set("search", search);
      if (filterDept) params.set("department_id", filterDept);
      if (filterFace) params.set("face_registered", filterFace);
      const [sData, dData, cData, clsData] = await Promise.all([
        apiRequest<Student[]>(`/students?${params.toString()}`),
        apiRequest<Department[]>("/departments"),
        apiRequest<Course[]>("/courses"),
        apiRequest<ClassRoom[]>("/classes"),
      ]);
      setStudents(sData);
      setDepartments(dData);
      setCourses(cData);
      setClasses(clsData);
    } catch (err) {
      setFeedback({ type: "danger", msg: err instanceof Error ? err.message : "Failed to load students" });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [filterDept, filterFace]);

  const openCreate = () => {
    setEditing(null);
    setForm({
      full_name: "",
      roll_number: "",
      email: "",
      password: "Student@123",
      phone: "",
      department_id: departments[0]?.id ? String(departments[0].id) : "",
      course_id: courses[0]?.id ? String(courses[0].id) : "",
      semester: 1,
      section: "A",
      profile_picture_base64: "",
      class_ids: classes[0]?.id ? [classes[0].id] : [],
      biometric_consent_given: false,
    });
    setModalOpen(true);
  };

  const openEdit = (st: Student) => {
    setEditing(st);
    setForm({
      full_name: st.full_name,
      roll_number: st.roll_number,
      email: st.email,
      password: "",
      phone: st.phone || "",
      department_id: st.department_id ? String(st.department_id) : "",
      course_id: st.course_id ? String(st.course_id) : "",
      semester: st.semester,
      section: st.section,
      profile_picture_base64: "",
      class_ids: st.enrolled_class_ids,
      biometric_consent_given: st.biometric_consent_given,
    });
    setModalOpen(true);
  };

  const handlePhotoUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      setForm((prev) => ({ ...prev, profile_picture_base64: String(reader.result || "") }));
    };
    reader.readAsDataURL(file);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    try {
      if (editing) {
        await apiRequest(`/students/${editing.id}`, {
          method: "PUT",
          body: JSON.stringify({
            full_name: form.full_name,
            roll_number: form.roll_number,
            email: form.email,
            phone: form.phone || null,
            department_id: form.department_id ? Number(form.department_id) : null,
            course_id: form.course_id ? Number(form.course_id) : null,
            semester: Number(form.semester),
            section: form.section,
            profile_picture_base64: form.profile_picture_base64 || null,
            biometric_consent_given: form.biometric_consent_given,
          }),
        });
        setFeedback({ type: "success", msg: `Updated student ${form.full_name}` });
      } else {
        const created = await apiRequest<Student>("/students", {
          method: "POST",
          body: JSON.stringify({
            full_name: form.full_name,
            roll_number: form.roll_number,
            email: form.email,
            password: form.password || "Student@123",
            phone: form.phone || null,
            department_id: form.department_id ? Number(form.department_id) : null,
            course_id: form.course_id ? Number(form.course_id) : null,
            semester: Number(form.semester),
            section: form.section,
            profile_picture_base64: form.profile_picture_base64 || null,
            class_ids: form.class_ids,
            biometric_consent_given: form.biometric_consent_given,
          }),
        });
        setFeedback({ type: "success", msg: `Registered student ${created.full_name} (${created.roll_number})` });
      }
      setModalOpen(false);
      await loadAll();
    } catch (err) {
      setFeedback({ type: "danger", msg: err instanceof Error ? err.message : "Save failed" });
    }
  };

  const handleDelete = async (st: Student) => {
    if (!window.confirm(`Delete student ${st.full_name} (${st.roll_number})? This removes all their records.`)) return;
    try {
      await apiRequest(`/students/${st.id}`, { method: "DELETE" });
      setFeedback({ type: "success", msg: `Deleted ${st.full_name}` });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "danger", msg: err instanceof Error ? err.message : "Delete failed" });
    }
  };

  const toggleClassId = (cid: number) => {
    setForm((prev) => ({
      ...prev,
      class_ids: prev.class_ids.includes(cid)
        ? prev.class_ids.filter((x) => x !== cid)
        : [...prev.class_ids, cid],
    }));
  };

  return (
    <Layout title="Student Registration & Directory" subtitle="Manage student profiles, enrollments, and face status">
      <div className="space-y-5">
        {feedback && <Alert variant={feedback.type}>{feedback.msg}</Alert>}

        <Card>
          <CardContent className="p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3 flex-1">
              <div className="relative min-w-[220px] flex-1 max-w-sm">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                <Input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && loadAll()}
                  placeholder="Search name, roll no, email..."
                  className="pl-9"
                />
              </div>
              <Select
                value={filterDept}
                onChange={(e) => setFilterDept(e.target.value)}
                className="w-48"
              >
                <option value="">All Departments</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </Select>
              <Select
                value={filterFace}
                onChange={(e) => setFilterFace(e.target.value)}
                className="w-44"
              >
                <option value="">All Face Status</option>
                <option value="true">Face Registered</option>
                <option value="false">Pending Face</option>
              </Select>
              <Button variant="outline" onClick={loadAll}>
                Search
              </Button>
            </div>
            {isAdmin && (
              <Button onClick={openCreate}>
                <Plus className="w-4 h-4" /> Register Student
              </Button>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-5 py-3 text-left">Student</th>
                  <th className="px-5 py-3 text-left">Roll No</th>
                  <th className="px-5 py-3 text-left">Department / Course</th>
                  <th className="px-5 py-3 text-left">Sem / Sec</th>
                  <th className="px-5 py-3 text-left">Biometric Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {loading ? (
                  <tr>
                    <td colSpan={6} className="px-5 py-10 text-center text-slate-400">
                      Loading students...
                    </td>
                  </tr>
                ) : students.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-5 py-10 text-center text-slate-400">
                      No students found.
                    </td>
                  </tr>
                ) : (
                  students.map((st) => (
                    <tr key={st.id} className="hover:bg-slate-50/70">
                      <td className="px-5 py-3.5">
                        <div className="flex items-center gap-3">
                          {st.profile_picture_url ? (
                            <img
                              src={`${BACKEND_ORIGIN}${st.profile_picture_url}`}
                              alt={st.full_name}
                              className="h-9 w-9 rounded-full object-cover border border-slate-200"
                            />
                          ) : (
                            <div className="h-9 w-9 rounded-full bg-blue-100 text-blue-700 flex items-center justify-center font-bold text-xs">
                              {st.full_name.slice(0, 2).toUpperCase()}
                            </div>
                          )}
                          <div>
                            <p className="font-semibold text-slate-900">{st.full_name}</p>
                            <p className="text-xs text-slate-400">{st.email}</p>
                          </div>
                        </div>
                      </td>
                      <td className="px-5 py-3.5 font-mono text-xs font-semibold text-slate-700">
                        {st.roll_number}
                      </td>
                      <td className="px-5 py-3.5">
                        <p className="text-slate-700">{st.department_name || "—"}</p>
                        <p className="text-xs text-slate-400">{st.course_name || "—"}</p>
                      </td>
                      <td className="px-5 py-3.5 text-slate-600">
                        Sem {st.semester} • Sec {st.section}
                      </td>
                      <td className="px-5 py-3.5">
                        <Badge variant={st.face_registered ? "success" : "warning"}>
                          {st.face_registered
                            ? `Registered (${st.embedding_count})`
                            : "Not Registered"}
                        </Badge>
                      </td>
                      <td className="px-5 py-3.5 text-right space-x-1.5 whitespace-nowrap">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => navigate(`/face-registration?studentId=${st.id}`)}
                        >
                          <ScanFace className="w-3.5 h-3.5 text-purple-600" />
                          {st.face_registered ? "Re-Enroll" : "Enroll Face"}
                        </Button>
                        {isAdmin && (
                          <>
                            <Button size="sm" variant="ghost" onClick={() => openEdit(st)}>
                              <Edit2 className="w-3.5 h-3.5" />
                            </Button>
                            <Button size="sm" variant="ghost" onClick={() => handleDelete(st)}>
                              <Trash2 className="w-3.5 h-3.5 text-rose-600" />
                            </Button>
                          </>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </CardContent>
        </Card>

        <Modal
          open={modalOpen}
          onClose={() => setModalOpen(false)}
          title={editing ? "Edit Student" : "Register New Student"}
          maxWidth="max-w-2xl"
        >
          <form onSubmit={handleSave} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Full Name *</label>
                <Input
                  required
                  value={form.full_name}
                  onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Roll Number / Student ID *</label>
                <Input
                  required
                  value={form.roll_number}
                  onChange={(e) => setForm({ ...form, roll_number: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Email *</label>
                <Input
                  type="email"
                  required
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Phone Number</label>
                <Input
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Department</label>
                <Select
                  value={form.department_id}
                  onChange={(e) => setForm({ ...form, department_id: e.target.value })}
                >
                  <option value="">Select Department</option>
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </Select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Course</label>
                <Select
                  value={form.course_id}
                  onChange={(e) => setForm({ ...form, course_id: e.target.value })}
                >
                  <option value="">Select Course</option>
                  {courses.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </Select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Semester</label>
                <Input
                  type="number"
                  min={1}
                  max={12}
                  value={form.semester}
                  onChange={(e) => setForm({ ...form, semester: Number(e.target.value) })}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Section</label>
                <Input
                  value={form.section}
                  onChange={(e) => setForm({ ...form, section: e.target.value })}
                />
              </div>
              {!editing && (
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Initial Portal Password</label>
                  <Input
                    type="password"
                    value={form.password}
                    onChange={(e) => setForm({ ...form, password: e.target.value })}
                  />
                </div>
              )}
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Profile Picture</label>
                <label className="flex items-center gap-2 px-3 py-2 rounded-xl border border-dashed border-slate-300 cursor-pointer hover:bg-slate-50 text-xs text-slate-600">
                  <Upload className="w-4 h-4" />
                  <span>{form.profile_picture_base64 ? "Photo selected" : "Upload JPG/PNG"}</span>
                  <input type="file" accept="image/*" className="hidden" onChange={handlePhotoUpload} />
                </label>
              </div>
            </div>

            {!editing && classes.length > 0 && (
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1.5">Enroll in Classes</label>
                <div className="flex flex-wrap gap-2">
                  {classes.map((cls) => {
                    const checked = form.class_ids.includes(cls.id);
                    return (
                      <button
                        type="button"
                        key={cls.id}
                        onClick={() => toggleClassId(cls.id)}
                        className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                          checked
                            ? "bg-blue-50 border-blue-500 text-blue-700"
                            : "bg-white border-slate-200 text-slate-600"
                        }`}
                      >
                        {cls.code} — {cls.name}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            <label className="flex items-start gap-2.5 p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={form.biometric_consent_given}
                onChange={(e) => setForm({ ...form, biometric_consent_given: e.target.checked })}
                className="mt-0.5"
              />
              <span>
                Student has provided informed consent for biometric facial embedding extraction (encrypted at rest; raw images are discarded by default).
              </span>
            </label>

            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">{editing ? "Save Changes" : "Create Student"}</Button>
            </div>
          </form>
        </Modal>
      </div>
    </Layout>
  );
}
