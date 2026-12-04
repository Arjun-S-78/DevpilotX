import { useEffect, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { apiClient } from "../services/api";
import type { SystemInfo } from "../types/api";

export function SettingsPage() {
  const { user } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [sysInfo, setSysInfo] = useState<SystemInfo | null>(null);

  useEffect(() => {
    apiClient
      .get<SystemInfo>("/system/info")
      .then((res) => setSysInfo(res.data))
      .catch(() => setSysInfo(null));
  }, []);

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">Settings</h1>
        <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
          Account profile, workspace security posture, and appearance preferences.
        </p>
      </div>

      <section className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-6 space-y-4">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400">Workspace & Account</h2>
        <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
          <div>
            <dt className="text-xs text-zinc-500 dark:text-zinc-400">Name</dt>
            <dd className="font-medium text-zinc-900 dark:text-zinc-100 mt-0.5">{user?.full_name}</dd>
          </div>
          <div>
            <dt className="text-xs text-zinc-500 dark:text-zinc-400">Email</dt>
            <dd className="font-medium text-zinc-900 dark:text-zinc-100 mt-0.5">{user?.email}</dd>
          </div>
          <div>
            <dt className="text-xs text-zinc-500 dark:text-zinc-400">Role</dt>
            <dd className="font-medium capitalize text-zinc-900 dark:text-zinc-100 mt-0.5">{user?.role}</dd>
          </div>
          <div>
            <dt className="text-xs text-zinc-500 dark:text-zinc-400">Organization</dt>
            <dd className="font-medium text-zinc-900 dark:text-zinc-100 mt-0.5">{user?.organization_name ?? user?.organization_id}</dd>
          </div>
        </dl>
      </section>

      <section className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-6 flex items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">Theme Preference</h2>
          <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5">
            Switch between dark and light developer UI modes.
          </p>
        </div>
        <button
          type="button"
          onClick={toggleTheme}
          className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-900 px-4 py-2 text-sm font-medium text-zinc-800 dark:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-colors"
        >
          Current: {theme === "dark" ? "Dark" : "Light"}
        </button>
      </section>

      {sysInfo && (
        <section className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-6 space-y-2 text-sm">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400">Backend Platform Info</h2>
          <p className="text-zinc-800 dark:text-zinc-200 font-mono text-xs">
            {sysInfo.application} v{sysInfo.version} — {sysInfo.stage}
          </p>
          <p className="text-xs text-zinc-500 dark:text-zinc-400">{sysInfo.description}</p>
        </section>
      )}
    </div>
  );
}
