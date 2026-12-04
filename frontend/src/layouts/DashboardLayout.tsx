import {
  FileText,
  FolderGit2,
  GitCompareArrows,
  LayoutDashboard,
  LogOut,
  Moon,
  Network,
  Route,
  SearchCode,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Sun,
} from "lucide-react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { BrandLogo } from "../components/BrandLogo";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";

const navGroups = [
  {
    heading: "Workspace",
    items: [
      { to: "/", label: "Overview", icon: LayoutDashboard },
      { to: "/projects", label: "Projects", icon: FolderGit2 },
    ],
  },
  {
    heading: "Intelligence",
    items: [
      { to: "/explorer", label: "Repository Explorer", icon: SearchCode },
      { to: "/architecture", label: "Architecture Map", icon: Network },
      { to: "/impact-twin", label: "ImpactTwin", icon: Route },
      { to: "/change-impact", label: "Change Impact", icon: GitCompareArrows },
    ],
  },
  {
    heading: "Verification",
    items: [
      { to: "/contracts", label: "API Contracts", icon: ShieldCheck },
      { to: "/simulator", label: "Failure Simulator", icon: ShieldAlert },
      { to: "/reports", label: "Reports", icon: FileText },
      { to: "/settings", label: "Settings", icon: Settings },
    ],
  },
];

const ROUTE_TITLES: Array<[string, string]> = [
  ["/projects/", "Project Workspace"],
  ["/projects", "Projects"],
  ["/explorer", "Repository Explorer"],
  ["/architecture", "Architecture Map"],
  ["/impact-twin", "ImpactTwin"],
  ["/change-impact", "Change Impact Analysis"],
  ["/contracts", "API Contract Intelligence"],
  ["/simulator", "Failure Simulator"],
  ["/reports", "Analysis Reports"],
  ["/settings", "Workspace Settings"],
  ["/", "Platform Overview"],
];

export function DashboardLayout() {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const { pathname } = useLocation();

  const currentSection =
    ROUTE_TITLES.find(([prefix]) => (prefix === "/" ? pathname === "/" : pathname.startsWith(prefix)))?.[1] ??
    "DevPilot X";

  const initials = (user?.full_name ?? "DP")
    .split(" ")
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="min-h-screen bg-zinc-50 text-zinc-900 dark:bg-[#09090b] dark:text-zinc-100 flex">
      <aside className="w-64 shrink-0 border-r border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#0c0c0f] flex flex-col">
        <div className="h-14 px-4 border-b border-zinc-200 dark:border-zinc-800/90 flex items-center">
          <BrandLogo size="sm" subtitle="Reliability Platform" />
        </div>

        <nav className="flex-1 px-3 py-4 space-y-5 overflow-y-auto">
          {navGroups.map((group) => (
            <div key={group.heading}>
              <div className="px-2.5 mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-zinc-400 dark:text-zinc-500">
                {group.heading}
              </div>
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === "/"}
                      className={({ isActive }) =>
                        `group flex items-center gap-2.5 px-2.5 py-1.5 rounded-md text-[13px] font-medium transition-colors ${
                          isActive
                            ? "bg-zinc-900 text-white dark:bg-zinc-800/90 dark:text-white shadow-xs"
                            : "text-zinc-600 hover:text-zinc-900 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:text-zinc-100 dark:hover:bg-zinc-800/50"
                        }`
                      }
                    >
                      <Icon className="h-4 w-4 shrink-0 opacity-85" />
                      <span className="truncate">{item.label}</span>
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="p-3 border-t border-zinc-200 dark:border-zinc-800/90 space-y-2.5">
          <div className="flex items-center gap-2.5 px-2 py-1.5 rounded-lg bg-zinc-50 dark:bg-zinc-900/80 border border-zinc-200/80 dark:border-zinc-800">
            <div className="h-7 w-7 rounded-md bg-cyan-600/15 text-cyan-700 dark:text-cyan-300 border border-cyan-500/20 flex items-center justify-center text-xs font-semibold shrink-0">
              {initials}
            </div>
            <div className="min-w-0 flex-1">
              <div className="text-xs font-medium truncate">{user?.full_name}</div>
              <div className="text-[11px] text-zinc-500 dark:text-zinc-400 truncate">
                {user?.organization_name ?? user?.role}
              </div>
            </div>
            <button
              type="button"
              onClick={logout}
              title="Sign out"
              aria-label="Sign out"
              className="p-1.5 rounded-md text-zinc-400 hover:text-rose-500 hover:bg-zinc-200/60 dark:hover:bg-zinc-800 transition-colors"
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="h-14 shrink-0 border-b border-zinc-200 dark:border-zinc-800/90 bg-white/80 dark:bg-[#0c0c0f]/80 backdrop-blur-sm px-6 flex items-center justify-between gap-4 sticky top-0 z-20">
          <div className="flex items-center gap-2 text-xs text-zinc-500 dark:text-zinc-400">
            <span className="font-mono text-zinc-400 dark:text-zinc-500">workspace</span>
            <span>/</span>
            <span className="font-medium text-zinc-900 dark:text-zinc-100">{currentSection}</span>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-full border border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900 text-[11px] text-zinc-600 dark:text-zinc-300">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              <span>Evidence Engine Ready</span>
            </div>

            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle theme"
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-medium border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-colors"
            >
              {theme === "dark" ? (
                <>
                  <Moon className="h-3.5 w-3.5 text-cyan-400" />
                  <span className="hidden sm:inline">Dark</span>
                </>
              ) : (
                <>
                  <Sun className="h-3.5 w-3.5 text-amber-500" />
                  <span className="hidden sm:inline">Light</span>
                </>
              )}
            </button>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto">
          <div className="max-w-7xl mx-auto p-6 md:p-8">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
