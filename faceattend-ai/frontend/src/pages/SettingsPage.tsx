import React, { useEffect, useState } from "react";
import { Database, Save, Shield } from "lucide-react";
import { Layout } from "@/components/Layout";
import { Alert, Button, Card, CardContent, CardHeader, Input } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import type { SystemSettingItem } from "@/types";

interface BackupItem {
  filename: string;
  size_bytes: number;
  created_at: string;
}

export function SettingsPage() {
  const [settings, setSettings] = useState<SystemSettingItem[]>([]);
  const [backups, setBackups] = useState<BackupItem[]>([]);
  const [feedback, setFeedback] = useState<{ type: "success" | "danger"; msg: string } | null>(null);
  const [saving, setSaving] = useState(false);

  const load = async () => {
    const [sList, bList] = await Promise.all([
      apiRequest<SystemSettingItem[]>("/settings"),
      apiRequest<BackupItem[]>("/backups"),
    ]);
    setSettings(sList);
    setBackups(bList);
  };

  useEffect(() => {
    load();
  }, []);

  const updateValue = (key: string, val: string) => {
    setSettings((prev) => prev.map((s) => (s.key === key ? { ...s, value: val } : s)));
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setFeedback(null);
    try {
      await apiRequest("/settings", {
        method: "PUT",
        body: JSON.stringify({
          settings: settings.map((s) => ({ key: s.key, value: s.value })),
        }),
      });
      setFeedback({ type: "success", msg: "System & biometric security policies saved." });
    } catch (err) {
      setFeedback({ type: "danger", msg: err instanceof Error ? err.message : "Failed to save settings" });
    } finally {
      setSaving(false);
    }
  };

  const handleBackup = async () => {
    setFeedback(null);
    try {
      const res = await apiRequest<{ filename: string }>("/backups", { method: "POST" });
      setFeedback({ type: "success", msg: `Database backup created: ${res.filename}` });
      await load();
    } catch (err) {
      setFeedback({ type: "danger", msg: err instanceof Error ? err.message : "Backup failed" });
    }
  };

  return (
    <Layout title="System Settings & Backups" subtitle="Configure AI thresholds, privacy retention policies, and backups">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-7">
          <CardHeader className="flex items-center gap-2">
            <Shield className="w-4 h-4 text-blue-600" />
            <h2 className="font-semibold text-slate-900">Biometric & Attendance Policies</h2>
          </CardHeader>
          <CardContent>
            {feedback && <Alert variant={feedback.type} className="mb-4">{feedback.msg}</Alert>}
            <form onSubmit={handleSave} className="space-y-4">
              {settings.map((s) => (
                <div key={s.key} className="grid grid-cols-1 sm:grid-cols-2 gap-3 items-center pb-3 border-b border-slate-100">
                  <div>
                    <p className="text-sm font-semibold text-slate-800">{s.key}</p>
                    <p className="text-xs text-slate-400">{s.description}</p>
                  </div>
                  <Input
                    value={s.value}
                    onChange={(e) => updateValue(s.key, e.target.value)}
                  />
                </div>
              ))}
              <Button type="submit" disabled={saving}>
                <Save className="w-4 h-4" /> {saving ? "Saving..." : "Save Configuration"}
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader className="flex flex-row items-center justify-between">
            <div className="flex items-center gap-2">
              <Database className="w-4 h-4 text-purple-600" />
              <h2 className="font-semibold text-slate-900">Database Backups</h2>
            </div>
            <Button size="sm" onClick={handleBackup}>Create Backup</Button>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {backups.length === 0 ? (
              <p className="text-xs text-slate-400 py-6 text-center">No backups created yet.</p>
            ) : (
              backups.map((b) => (
                <div key={b.filename} className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between text-xs">
                  <div>
                    <p className="font-semibold text-slate-800">{b.filename}</p>
                    <p className="text-slate-400">{formatDateTime(b.created_at)}</p>
                  </div>
                  <span className="font-mono text-slate-600">
                    {(b.size_bytes / 1024).toFixed(1)} KB
                  </span>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
}
