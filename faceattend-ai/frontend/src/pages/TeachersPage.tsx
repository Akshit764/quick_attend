import React, { useEffect, useState } from "react";
import { Edit2, Plus, Trash2 } from "lucide-react";
import { Layout } from "@/components/Layout";
import { Alert, Badge, Button, Card, CardContent, Input, Modal, Select } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { Department, Teacher } from "@/types";

export function TeachersPage() {
  const [teachers, setTeachers] = useState<Teacher[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Teacher | null>(null);
  const [feedback, setFeedback] = useState<{ type: "success" | "danger"; msg: string } | null>(null);

  const [form, setForm] = useState({
    full_name: "",
    email: "",
    password: "Teacher@123",
    employee_id: "",
    phone: "",
    department_id: "",
    designation: "Assistant Professor",
  });

  const load = async () => {
    const [tList, dList] = await Promise.all([
      apiRequest<Teacher[]>("/teachers"),
      apiRequest<Department[]>("/departments"),
    ]);
    setTeachers(tList);
    setDepartments(dList);
  };

  useEffect(() => {
    load();
  }, []);

  const openCreate = () => {
    setEditing(null);
    setForm({
      full_name: "",
      email: "",
      password: "Teacher@123",
      employee_id: "",
      phone: "",
      department_id: departments[0]?.id ? String(departments[0].id) : "",
      designation: "Assistant Professor",
    });
    setModalOpen(true);
  };

  const openEdit = (t: Teacher) => {
    setEditing(t);
    setForm({
      full_name: t.full_name,
      email: t.email,
      password: "",
      employee_id: t.employee_id,
      phone: t.phone || "",
      department_id: t.department_id ? String(t.department_id) : "",
      designation: t.designation || "",
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    try {
      if (editing) {
        await apiRequest(`/teachers/${editing.id}`, {
          method: "PUT",
          body: JSON.stringify({
            full_name: form.full_name,
            phone: form.phone || null,
            department_id: form.department_id ? Number(form.department_id) : null,
            designation: form.designation,
          }),
        });
        setFeedback({ type: "success", msg: `Updated ${form.full_name}` });
      } else {
        await apiRequest("/teachers", {
          method: "POST",
          body: JSON.stringify({
            ...form,
            department_id: form.department_id ? Number(form.department_id) : null,
          }),
        });
        setFeedback({ type: "success", msg: `Added teacher ${form.full_name}` });
      }
      setModalOpen(false);
      await load();
    } catch (err) {
      setFeedback({ type: "danger", msg: err instanceof Error ? err.message : "Operation failed" });
    }
  };

  const handleDelete = async (t: Teacher) => {
    if (!window.confirm(`Remove teacher ${t.full_name}?`)) return;
    await apiRequest(`/teachers/${t.id}`, { method: "DELETE" });
    setFeedback({ type: "success", msg: `Deleted ${t.full_name}` });
    await load();
  };

  return (
    <Layout title="Faculty & Teacher Management" subtitle="Manage teaching staff, departments, and roles">
      <div className="space-y-5">
        {feedback && <Alert variant={feedback.type}>{feedback.msg}</Alert>}

        <div className="flex justify-end">
          <Button onClick={openCreate}>
            <Plus className="w-4 h-4" /> Add Teacher
          </Button>
        </div>

        <Card>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-5 py-3 text-left">Teacher</th>
                  <th className="px-5 py-3 text-left">Employee ID</th>
                  <th className="px-5 py-3 text-left">Department</th>
                  <th className="px-5 py-3 text-left">Designation</th>
                  <th className="px-5 py-3 text-left">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {teachers.map((t) => (
                  <tr key={t.id}>
                    <td className="px-5 py-3.5">
                      <p className="font-semibold text-slate-900">{t.full_name}</p>
                      <p className="text-xs text-slate-400">{t.email}</p>
                    </td>
                    <td className="px-5 py-3.5 font-mono text-xs">{t.employee_id}</td>
                    <td className="px-5 py-3.5">{t.department_name || "—"}</td>
                    <td className="px-5 py-3.5 text-slate-600">{t.designation || "—"}</td>
                    <td className="px-5 py-3.5">
                      <Badge variant={t.is_active ? "success" : "danger"}>
                        {t.is_active ? "Active" : "Inactive"}
                      </Badge>
                    </td>
                    <td className="px-5 py-3.5 text-right space-x-1">
                      <Button size="sm" variant="ghost" onClick={() => openEdit(t)}>
                        <Edit2 className="w-3.5 h-3.5" />
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => handleDelete(t)}>
                        <Trash2 className="w-3.5 h-3.5 text-rose-600" />
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>

        <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? "Edit Teacher" : "Add Teacher"}>
          <form onSubmit={handleSave} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Full Name *</label>
              <Input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            </div>
            {!editing && (
              <>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">Employee ID *</label>
                    <Input required value={form.employee_id} onChange={(e) => setForm({ ...form, employee_id: e.target.value })} />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">Email *</label>
                    <Input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Initial Password *</label>
                  <Input type="password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
                </div>
              </>
            )}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Phone</label>
                <Input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Designation</label>
                <Input value={form.designation} onChange={(e) => setForm({ ...form, designation: e.target.value })} />
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Department</label>
              <Select value={form.department_id} onChange={(e) => setForm({ ...form, department_id: e.target.value })}>
                <option value="">Select Department</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </Select>
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>Cancel</Button>
              <Button type="submit">{editing ? "Save Changes" : "Create Teacher"}</Button>
            </div>
          </form>
        </Modal>
      </div>
    </Layout>
  );
}
