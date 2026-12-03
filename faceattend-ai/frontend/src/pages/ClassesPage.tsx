import React, { useEffect, useState } from "react";
import { Edit2, Plus, Trash2, UserPlus } from "lucide-react";
import { Layout } from "@/components/Layout";
import { Alert, Badge, Button, Card, CardContent, Input, Modal, Select } from "@/components/ui/primitives";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
import type { ClassRoom, Course, Department, Student, Teacher } from "@/types";

export function ClassesPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "ADMIN";

  const [classes, setClasses] = useState<ClassRoom[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [courses, setCourses] = useState<Course[]>([]);
  const [teachers, setTeachers] = useState<Teacher[]>([]);
  const [students, setStudents] = useState<Student[]>([]);
  const [feedback, setFeedback] = useState<{ type: "success" | "danger"; msg: string } | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<ClassRoom | null>(null);
  const [enrollModalClass, setEnrollModalClass] = useState<ClassRoom | null>(null);
  const [selectedStudentIds, setSelectedStudentIds] = useState<number[]>([]);

  const [form, setForm] = useState({
    name: "",
    code: "",
    department_id: "",
    course_id: "",
    semester: 1,
    section: "A",
    academic_year: "2026-2027",
    teacher_id: "",
  });

  const load = async () => {
    const [cls, deps, crs, tchs, stus] = await Promise.all([
      apiRequest<ClassRoom[]>("/classes"),
      apiRequest<Department[]>("/departments"),
      apiRequest<Course[]>("/courses"),
      isAdmin ? apiRequest<Teacher[]>("/teachers") : Promise.resolve([]),
      apiRequest<Student[]>("/students"),
    ]);
    setClasses(cls);
    setDepartments(deps);
    setCourses(crs);
    setTeachers(tchs);
    setStudents(stus);
  };

  useEffect(() => {
    load();
  }, []);

  const openCreate = () => {
    setEditing(null);
    setForm({
      name: "",
      code: "",
      department_id: departments[0]?.id ? String(departments[0].id) : "",
      course_id: courses[0]?.id ? String(courses[0].id) : "",
      semester: 1,
      section: "A",
      academic_year: "2026-2027",
      teacher_id: teachers[0]?.id ? String(teachers[0].id) : "",
    });
    setModalOpen(true);
  };

  const openEdit = (c: ClassRoom) => {
    setEditing(c);
    setForm({
      name: c.name,
      code: c.code,
      department_id: c.department_id ? String(c.department_id) : "",
      course_id: c.course_id ? String(c.course_id) : "",
      semester: c.semester,
      section: c.section,
      academic_year: c.academic_year,
      teacher_id: c.teacher_id ? String(c.teacher_id) : "",
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    try {
      const payload = {
        name: form.name,
        code: form.code,
        department_id: form.department_id ? Number(form.department_id) : null,
        course_id: form.course_id ? Number(form.course_id) : null,
        semester: Number(form.semester),
        section: form.section,
        academic_year: form.academic_year,
        teacher_id: form.teacher_id ? Number(form.teacher_id) : null,
      };
      if (editing) {
        await apiRequest(`/classes/${editing.id}`, { method: "PUT", body: JSON.stringify(payload) });
        setFeedback({ type: "success", msg: `Updated class ${form.name}` });
      } else {
        await apiRequest("/classes", { method: "POST", body: JSON.stringify(payload) });
        setFeedback({ type: "success", msg: `Created class ${form.name}` });
      }
      setModalOpen(false);
      await load();
    } catch (err) {
      setFeedback({ type: "danger", msg: err instanceof Error ? err.message : "Failed to save class" });
    }
  };

  const handleDelete = async (c: ClassRoom) => {
    if (!window.confirm(`Delete class ${c.name}?`)) return;
    await apiRequest(`/classes/${c.id}`, { method: "DELETE" });
    setFeedback({ type: "success", msg: `Deleted ${c.name}` });
    await load();
  };

  const openEnroll = (c: ClassRoom) => {
    setEnrollModalClass(c);
    setSelectedStudentIds(
      students.filter((s) => s.enrolled_class_ids.includes(c.id)).map((s) => s.id)
    );
  };

  const saveEnrollments = async () => {
    if (!enrollModalClass) return;
    try {
      const res = await apiRequest<{ message: string }>("/enrollments", {
        method: "POST",
        body: JSON.stringify({ class_id: enrollModalClass.id, student_ids: selectedStudentIds }),
      });
      setFeedback({ type: "success", msg: res.message });
      setEnrollModalClass(null);
      await load();
    } catch (err) {
      setFeedback({ type: "danger", msg: err instanceof Error ? err.message : "Enrollment failed" });
    }
  };

  return (
    <Layout title="Class & Enrollment Management" subtitle="Create cohorts, manage semesters & sections, and enroll students">
      <div className="space-y-5">
        {feedback && <Alert variant={feedback.type}>{feedback.msg}</Alert>}

        {isAdmin && (
          <div className="flex justify-end">
            <Button onClick={openCreate}>
              <Plus className="w-4 h-4" /> Create Class
            </Button>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {classes.map((c) => (
            <Card key={c.id} className="hover:shadow-md transition-shadow">
              <CardContent className="p-5 space-y-3">
                <div className="flex items-start justify-between">
                  <div>
                    <Badge variant="purple">{c.code}</Badge>
                    <h3 className="font-bold text-slate-900 mt-2">{c.name}</h3>
                    <p className="text-xs text-slate-500">
                      {c.department_name || "General"} • Sem {c.semester} • Sec {c.section}
                    </p>
                  </div>
                  {isAdmin && (
                    <div className="flex gap-1">
                      <Button size="sm" variant="ghost" onClick={() => openEdit(c)}>
                        <Edit2 className="w-3.5 h-3.5" />
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => handleDelete(c)}>
                        <Trash2 className="w-3.5 h-3.5 text-rose-600" />
                      </Button>
                    </div>
                  )}
                </div>

                <div className="text-xs text-slate-600 space-y-1 pt-2 border-t border-slate-100">
                  <p>
                    Class Coordinator: <strong>{c.teacher_name || "Unassigned"}</strong>
                  </p>
                  <p>
                    Academic Year: <strong>{c.academic_year}</strong>
                  </p>
                </div>

                <div className="flex items-center justify-between pt-2">
                  <div className="flex gap-2">
                    <Badge variant="info">{c.student_count} Students</Badge>
                    <Badge variant="default">{c.subject_count} Subjects</Badge>
                  </div>
                  {isAdmin && (
                    <Button size="sm" variant="outline" onClick={() => openEnroll(c)}>
                      <UserPlus className="w-3.5 h-3.5" /> Enroll
                    </Button>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>

        <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? "Edit Class" : "Create Class"}>
          <form onSubmit={handleSave} className="space-y-4">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Class Name *</label>
                <Input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Class Code *</label>
                <Input required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} placeholder="CSE-5A" />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Department</label>
                <Select value={form.department_id} onChange={(e) => setForm({ ...form, department_id: e.target.value })}>
                  <option value="">None</option>
                  {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </Select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Course</label>
                <Select value={form.course_id} onChange={(e) => setForm({ ...form, course_id: e.target.value })}>
                  <option value="">None</option>
                  {courses.map((cr) => <option key={cr.id} value={cr.id}>{cr.name}</option>)}
                </Select>
              </div>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Semester</label>
                <Input type="number" min={1} max={12} value={form.semester} onChange={(e) => setForm({ ...form, semester: Number(e.target.value) })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Section</label>
                <Input value={form.section} onChange={(e) => setForm({ ...form, section: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Academic Year</label>
                <Input value={form.academic_year} onChange={(e) => setForm({ ...form, academic_year: e.target.value })} />
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Assigned Teacher</label>
              <Select value={form.teacher_id} onChange={(e) => setForm({ ...form, teacher_id: e.target.value })}>
                <option value="">Unassigned</option>
                {teachers.map((t) => <option key={t.id} value={t.id}>{t.full_name} ({t.employee_id})</option>)}
              </Select>
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>Cancel</Button>
              <Button type="submit">{editing ? "Save Changes" : "Create Class"}</Button>
            </div>
          </form>
        </Modal>

        <Modal
          open={Boolean(enrollModalClass)}
          onClose={() => setEnrollModalClass(null)}
          title={`Enroll Students in ${enrollModalClass?.name || ""}`}
        >
          <div className="space-y-4">
            <div className="max-h-72 overflow-y-auto space-y-2">
              {students.map((s) => {
                const checked = selectedStudentIds.includes(s.id);
                return (
                  <label
                    key={s.id}
                    className="flex items-center justify-between p-2.5 rounded-xl border border-slate-200 cursor-pointer hover:bg-slate-50 text-sm"
                  >
                    <div>
                      <p className="font-medium text-slate-900">{s.full_name}</p>
                      <p className="text-xs text-slate-400">{s.roll_number} • Sem {s.semester}</p>
                    </div>
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() =>
                        setSelectedStudentIds((prev) =>
                          prev.includes(s.id) ? prev.filter((x) => x !== s.id) : [...prev, s.id]
                        )
                      }
                    />
                  </label>
                );
              })}
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setEnrollModalClass(null)}>Cancel</Button>
              <Button onClick={saveEnrollments}>Save Enrollments</Button>
            </div>
          </div>
        </Modal>
      </div>
    </Layout>
  );
}
