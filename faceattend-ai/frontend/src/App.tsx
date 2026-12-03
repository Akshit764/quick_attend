import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import { AdminDashboardPage } from "@/pages/AdminDashboardPage";
import { AttendanceRecordsPage } from "@/pages/AttendanceRecordsPage";
import { ClassesPage } from "@/pages/ClassesPage";
import { FaceRegistrationPage } from "@/pages/FaceRegistrationPage";
import { LiveAttendancePage } from "@/pages/LiveAttendancePage";
import { LoginPage } from "@/pages/LoginPage";
import { ReportsPage } from "@/pages/ReportsPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { StudentDashboardPage } from "@/pages/StudentDashboardPage";
import { StudentsPage } from "@/pages/StudentsPage";
import { SubjectsPage } from "@/pages/SubjectsPage";
import { TeacherDashboardPage } from "@/pages/TeacherDashboardPage";
import { TeachersPage } from "@/pages/TeachersPage";
import type { RoleName } from "@/types";

function ProtectedRoute({
  allowedRoles,
  children,
}: {
  allowedRoles: RoleName[];
  children: React.ReactNode;
}) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center text-slate-500">
        Loading QuickAttend...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (!allowedRoles.includes(user.role)) {
    const home =
      user.role === "ADMIN"
        ? "/dashboard"
        : user.role === "TEACHER"
        ? "/teacher-dashboard"
        : "/student-dashboard";
    return <Navigate to={home} replace />;
  }
  return <>{children}</>;
}

function HomeRedirect() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role === "ADMIN") return <Navigate to="/dashboard" replace />;
  if (user.role === "TEACHER") return <Navigate to="/teacher-dashboard" replace />;
  return <Navigate to="/student-dashboard" replace />;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/" element={<HomeRedirect />} />

          <Route
            path="/dashboard"
            element={
              <ProtectedRoute allowedRoles={["ADMIN"]}>
                <AdminDashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/teacher-dashboard"
            element={
              <ProtectedRoute allowedRoles={["TEACHER", "ADMIN"]}>
                <TeacherDashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/student-dashboard"
            element={
              <ProtectedRoute allowedRoles={["STUDENT"]}>
                <StudentDashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/students"
            element={
              <ProtectedRoute allowedRoles={["ADMIN", "TEACHER"]}>
                <StudentsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/face-registration"
            element={
              <ProtectedRoute allowedRoles={["ADMIN", "TEACHER"]}>
                <FaceRegistrationPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/teachers"
            element={
              <ProtectedRoute allowedRoles={["ADMIN"]}>
                <TeachersPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/classes"
            element={
              <ProtectedRoute allowedRoles={["ADMIN", "TEACHER"]}>
                <ClassesPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/subjects"
            element={
              <ProtectedRoute allowedRoles={["ADMIN", "TEACHER"]}>
                <SubjectsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/live-attendance"
            element={
              <ProtectedRoute allowedRoles={["ADMIN", "TEACHER"]}>
                <LiveAttendancePage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/attendance-records"
            element={
              <ProtectedRoute allowedRoles={["ADMIN", "TEACHER", "STUDENT"]}>
                <AttendanceRecordsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/reports"
            element={
              <ProtectedRoute allowedRoles={["ADMIN", "TEACHER"]}>
                <ReportsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/settings"
            element={
              <ProtectedRoute allowedRoles={["ADMIN"]}>
                <SettingsPage />
              </ProtectedRoute>
            }
          />
          <Route path="*" element={<HomeRedirect />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
