import React, { useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  BarChart3,
  BookOpen,
  Camera,
  ClipboardList,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Menu,
  ScanFace,
  School,
  Settings,
  ShieldCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { cn } from "@/lib/utils";
import type { RoleName } from "@/types";

interface NavItem {
  label: string;
  to: string;
  icon: React.ComponentType<{ className?: string }>;
  roles: RoleName[];
}

export function Layout({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const role: RoleName = user?.role || "STUDENT";
  const dashboardRoute =
    role === "ADMIN"
      ? "/dashboard"
      : role === "TEACHER"
      ? "/teacher-dashboard"
      : "/student-dashboard";

  const navItems: NavItem[] = [
    { label: "Dashboard", to: dashboardRoute, icon: LayoutDashboard, roles: ["ADMIN", "TEACHER", "STUDENT"] },
    { label: "Students", to: "/students", icon: GraduationCap, roles: ["ADMIN", "TEACHER"] },
    { label: "Face Registration", to: "/face-registration", icon: ScanFace, roles: ["ADMIN", "TEACHER"] },
    { label: "Teachers", to: "/teachers", icon: Users, roles: ["ADMIN"] },
    { label: "Classes", to: "/classes", icon: School, roles: ["ADMIN", "TEACHER"] },
    { label: "Subjects", to: "/subjects", icon: BookOpen, roles: ["ADMIN", "TEACHER"] },
    { label: "Live Attendance", to: "/live-attendance", icon: Camera, roles: ["ADMIN", "TEACHER"] },
    { label: "Attendance Records", to: "/attendance-records", icon: ClipboardList, roles: ["ADMIN", "TEACHER", "STUDENT"] },
    { label: "Reports", to: "/reports", icon: BarChart3, roles: ["ADMIN", "TEACHER"] },
    { label: "Settings", to: "/settings", icon: Settings, roles: ["ADMIN"] },
  ];

  const visibleItems = navItems.filter((item) => item.roles.includes(role));

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const SidebarContent = () => (
    <div className="flex flex-col h-full bg-[#0b1324] text-slate-200 w-64">
      <div className="flex items-center gap-3 px-6 py-5 border-b border-slate-800/80">
        <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-blue-500 to-purple-600 flex items-center justify-center shadow-lg shadow-blue-500/25">
          <ShieldCheck className="w-6 h-6 text-white" />
        </div>
        <div>
          <p className="font-bold text-white tracking-tight leading-none">QuickAttend</p>
          <p className="text-[11px] text-blue-300 mt-1">Smart Biometric ERP</p>
        </div>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {visibleItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all",
                  isActive
                    ? "bg-gradient-to-r from-blue-600/90 to-purple-600/80 text-white shadow-md shadow-blue-900/40"
                    : "text-slate-300 hover:bg-slate-800/70 hover:text-white"
                )
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      <div className="p-4 border-t border-slate-800/80 space-y-3">
        <div className="rounded-xl bg-slate-800/60 px-3.5 py-2.5">
          <p className="text-xs font-semibold text-white truncate">{user?.full_name}</p>
          <p className="text-[11px] text-slate-400 truncate">{user?.email}</p>
          <span className="inline-block mt-1.5 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded-full bg-blue-500/20 text-blue-300">
            {role}
          </span>
        </div>
        <button
          onClick={handleLogout}
          className="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium text-rose-300 hover:bg-rose-500/15 hover:text-rose-200 transition-colors"
        >
          <LogOut className="w-4 h-4" />
          <span>Logout</span>
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block shrink-0">
        <div className="sticky top-0 h-screen">
          <SidebarContent />
        </div>
      </aside>

      {/* Mobile Sidebar */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="relative z-10">
            <SidebarContent />
          </div>
          <div
            className="flex-1 bg-slate-950/60 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <button
            onClick={() => setMobileOpen(false)}
            className="fixed top-4 right-4 z-20 p-2 rounded-lg bg-slate-900 text-white"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 bg-white/90 backdrop-blur border-b border-slate-200/80 px-4 sm:px-8 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-xl border border-slate-200 text-slate-600 hover:bg-slate-100"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div>
              <h1 className="text-xl font-bold text-slate-900 tracking-tight">{title}</h1>
              {subtitle && <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>}
            </div>
          </div>

          <div className="hidden sm:flex items-center gap-2 text-xs text-slate-500">
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-emerald-50 text-emerald-700 font-medium border border-emerald-200">
              <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
              AI Engine Online
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-8 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
