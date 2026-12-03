import React, { useEffect, useState } from "react";
import { Edit2, Plus, Trash2 } from "lucide-react";
import { Layout } from "@/components/Layout";
import { Alert, Badge, Button, Card, CardContent, Input, Modal, Select } from "@/components/ui/primitives";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
import type { ClassRoom, Subject, Teacher } from "@/types";

export function SubjectsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "ADMIN";

  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [classes, setClasses] = useState<ClassRoom[]>([]);
  const [teachers, setTeachers] = useState<Teacher[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Subject | null>(null);
  const [feedback, setFeedback] = useState<{ type: "success" | "danger"; msg: string } | null>(null);

  const [form, setForm] = useState({
    name: "",
    code: "",
    class_id: "",
    teacher_id: "",
    credits: 3,
  });

  const load = async () => {
    const [subs, cls, tchs] = await Promise.all([
      apiRequest<Subject[]>("/subjects"),
      apiRequest<ClassRoom[]>("/classes"),
      isAdmin ? apiRequest<Teacher[]>("/teachers") : Promise.resolve([]),
    ]);
    setSubjects(subs);
    setClasses(cls);
    setTeachers(tchs);
  };

  useEffect(() => {
    load();
  }, []);

  const openCreate = () => {
    setEditing(null);
    setForm({
      name: "",
      code: "",
      class_id: classes[0]?.id ? String(classes[0].id) : "",
      teacher_id: teachers[0]?.id ? String(teachers[0].id) : "",
      credits: 4,
    });
    setModalOpen(true);
  };

  const openEdit = (s: Subject) => {
    setEditing(s);
    setForm({
      name: s.name,
      code: s.code,
      class_id: String(s.class_id),
      teacher_id: s.teacher_id ? String(s.teacher_id) : "",
      credits: s.credits,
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
        class_id: Number(form.class_id),
        teacher_id: form.teacher_id ? Number(form.teacher_id) : null,
        credits: Number(form.credits),
      };
      if (editing) {
        await apiRequest(`/subjects/${editing.id}`, { method: "PUT", body: JSON.stringify(payload) });
        setFeedback({ type: "success", msg: `Updated subject ${form.name}` });
      } else {
        await apiRequest("/subjects", { method: "POST", body: JSON.stringify(payload) });
        setFeedback({ type: "success", msg: `Added subject ${form.name}` });
      }
      setModalOpen(false);
      await load();
    } catch (err) {
      setFeedback({ type: "danger", msg: err instanceof Error ? err.message : "Failed to save subject" });
    }
  };

  const handleDelete = async (s: Subject) => {
    if (!window.confirm(`Delete subject ${s.name}?`)) return;
    await apiRequest(`/subjects/${s.id}`, { method: "DELETE" });
    setFeedback({ type: "success", msg: `Deleted ${s.name}` });
    await load();
  };

  return (
    <Layout title="Subject Management" subtitle="Configure subjects, credit hours, and assigned faculty">
      <div className="space-y-5">
        {feedback && <Alert variant={feedback.type}>{feedback.msg}</Alert>}

        {isAdmin && (
          <div className="flex justify-end">
            <Button onClick={openCreate}>
              <Plus className="w-4 h-4" /> Add Subject
            </Button>
          </div>
        )}

        <Card>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-5 py-3 text-left">Code</th>
                  <th className="px-5 py-3 text-left">Subject Name</th>
                  <th className="px-5 py-3 text-left">Class</th>
                  <th className="px-5 py-3 text-left">Teacher</th>
                  <th className="px-5 py-3 text-left">Credits</th>
                  {isAdmin && <th className="px-5 py-3 text-right">Actions</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {subjects.map((s) => (
                  <tr key={s.id}>
                    <td className="px-5 py-3.5"><Badge variant="purple">{s.code}</Badge></td>
                    <td className="px-5 py-3.5 font-semibold text-slate-900">{s.name}</td>
                    <td className="px-5 py-3.5 text-slate-600">{s.class_name || "—"}</td>
                    <td className="px-5 py-3.5 text-slate-600">{s.teacher_name || "Unassigned"}</td>
                    <td className="px-5 py-3.5">{s.credits}</td>
                    {isAdmin && (
                      <td className="px-5 py-3.5 text-right space-x-1">
                        <Button size="sm" variant="ghost" onClick={() => openEdit(s)}>
                          <Edit2 className="w-3.5 h-3.5" />
                        </Button>
                        <Button size="sm" variant="ghost" onClick={() => handleDelete(s)}>
                          <Trash2 className="w-3.5 h-3.5 text-rose-600" />
                        </Button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>

        <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? "Edit Subject" : "Add Subject"}>
          <form onSubmit={handleSave} className="space-y-4">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Subject Name *</label>
                <Input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Subject Code *</label>
                <Input required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Class *</label>
              <Select required value={form.class_id} onChange={(e) => setForm({ ...form, class_id: e.target.value })}>
                {classes.map((c) => <option key={c.id} value={c.id}>{c.code} — {c.name}</option>)}
              </Select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Assigned Teacher</label>
                <Select value={form.teacher_id} onChange={(e) => setForm({ ...form, teacher_id: e.target.value })}>
                  <option value="">Unassigned</option>
                  {teachers.map((t) => <option key={t.id} value={t.id}>{t.full_name}</option>)}
                </Select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Credits</label>
                <Input type="number" min={1} max={10} value={form.credits} onChange={(e) => setForm({ ...form, credits: Number(e.target.value) })} />
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>Cancel</Button>
              <Button type="submit">{editing ? "Save Changes" : "Create Subject"}</Button>
            </div>
          </form>
        </Modal>
      </div>
    </Layout>
  );
}
