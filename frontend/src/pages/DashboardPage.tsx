import { useEffect, useState } from "react";
import { Activity, AlertTriangle, ArrowUpRight, Boxes, FolderGit2, GitBranch, Plus, Route } from "lucide-react";
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Link } from "react-router-dom";
import { apiClient } from "../services/api";
import type { DashboardOverview } from "../types/api";

const RISK_CHART_COLORS: Record<string, string> = {
  low: "#10b981",
  medium: "#06b6d4",
  high: "#f59e0b",
  critical: "#f43f5e",
};

const JOURNEY_CHART_COLORS: Record<string, string> = {
  mapped: "#10b981",
  unmapped: "#71717a",
  broken: "#f43f5e",
  unverified: "#f59e0b",
};

export function DashboardPage() {
  const [overview, setOverview] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiClient
      .get<DashboardOverview>("/dashboard/overview")
      .then((res) => {
        if (active) setOverview(res.data);
      })
      .catch(() => {
        if (active) setError("Failed to load live dashboard metrics.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return <div className="text-sm text-zinc-500 dark:text-zinc-400">Loading platform telemetry...</div>;
  }

  if (error || !overview) {
    return (
      <div className="rounded-xl border border-rose-300 dark:border-rose-500/40 bg-rose-50 dark:bg-rose-500/10 p-4 text-sm text-rose-700 dark:text-rose-300">
        {error ?? "Unable to load overview."}
      </div>
    );
  }

  const cards = [
    { label: "Total Projects", value: overview.total_projects, icon: FolderGit2, accent: "text-cyan-500" },
    { label: "Repositories Connected", value: overview.repositories_connected, icon: GitBranch, accent: "text-cyan-500" },
    { label: "Repositories Analyzed", value: overview.repositories_analyzed, icon: Activity, accent: "text-emerald-500" },
    { label: "Architecture Components", value: overview.architecture_components, icon: Boxes, accent: "text-zinc-400" },
    { label: "Active Analysis Runs", value: overview.active_analysis_runs, icon: Activity, accent: "text-amber-500" },
    { label: "High-Risk Changes", value: overview.high_risk_changes, icon: AlertTriangle, accent: "text-rose-500" },
    { label: "Affected Business Journeys", value: overview.affected_business_journeys, icon: Route, accent: "text-amber-500" },
  ];

  const riskData = Object.entries(overview.risk_distribution ?? {}).map(([name, count]) => ({ name, count }));
  const totalRiskCount = riskData.reduce((acc, item) => acc + item.count, 0);

  const journeyData = Object.entries(overview.journey_status_counts ?? {}).map(([name, count]) => ({ name, count }));
  const totalJourneyCount = journeyData.reduce((acc, item) => acc + item.count, 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Platform Overview</h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-0.5">
            Real-time engineering dependency, journey health, and change risk metrics.
          </p>
        </div>
        <Link
          to="/projects"
          className="inline-flex items-center gap-2 rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-cyan-600 dark:hover:bg-cyan-500 text-white px-4 py-2 text-xs font-medium transition-colors self-start"
        >
          <Plus className="h-4 w-4" />
          New Project
        </Link>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-4.5"
            >
              <div className="flex items-center justify-between text-zinc-500 dark:text-zinc-400 text-xs font-medium">
                <span>{card.label}</span>
                <Icon className={`h-4 w-4 ${card.accent}`} />
              </div>
              <div className="mt-2.5 text-2xl font-semibold tracking-tight tabular-nums">{card.value}</div>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <section className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold">Change Risk Distribution</h2>
            <Link
              to="/change-impact"
              className="inline-flex items-center gap-1 text-xs font-medium text-cyan-600 dark:text-cyan-400 hover:underline"
            >
              Analyze changes <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {totalRiskCount === 0 ? (
            <div className="h-44 rounded-lg border border-dashed border-zinc-200 dark:border-zinc-800 flex items-center justify-center text-xs text-zinc-500">
              No change impact analyses recorded yet.
            </div>
          ) : (
            <div className="h-44">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={riskData}>
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#71717a" }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#71717a" }} />
                  <Tooltip />
                  <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                    {riskData.map((entry) => (
                      <Cell key={entry.name} fill={RISK_CHART_COLORS[entry.name] ?? "#06b6d4"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>

        <section className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold">ImpactTwin Journey Health</h2>
            <Link
              to="/impact-twin"
              className="inline-flex items-center gap-1 text-xs font-medium text-cyan-600 dark:text-cyan-400 hover:underline"
            >
              Open ImpactTwin <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {totalJourneyCount === 0 ? (
            <div className="h-44 rounded-lg border border-dashed border-zinc-200 dark:border-zinc-800 flex items-center justify-center text-xs text-zinc-500">
              No ImpactTwin business journeys defined yet.
            </div>
          ) : (
            <div className="h-44">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={journeyData}>
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#71717a" }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#71717a" }} />
                  <Tooltip />
                  <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                    {journeyData.map((entry) => (
                      <Cell key={entry.name} fill={JOURNEY_CHART_COLORS[entry.name] ?? "#06b6d4"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>
      </div>

      <section className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-semibold">Recent Analysis Activity</h2>
          <Link to="/projects" className="text-xs font-medium text-cyan-600 dark:text-cyan-400 hover:underline">
            Manage projects
          </Link>
        </div>

        {overview.recent_analyses.length === 0 ? (
          <div className="rounded-lg border border-dashed border-zinc-200 dark:border-zinc-800 p-8 text-center">
            <Activity className="h-7 w-7 text-zinc-400 mx-auto mb-2.5" />
            <p className="text-sm font-medium">No analysis runs recorded yet</p>
            <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1 max-w-md mx-auto">
              Create a project and connect a read-only repository. Static ingestion and change impact runs will appear
              here with verified source evidence.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-zinc-100 dark:divide-zinc-800/80">
            {overview.recent_analyses.map((run) => (
              <Link
                key={run.id}
                to={`/projects/${run.project_id}`}
                className="py-2.5 px-2 -mx-2 flex items-center justify-between text-xs hover:bg-zinc-50 dark:hover:bg-zinc-900 rounded-lg transition-colors"
              >
                <div className="flex items-center gap-2.5">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                  <span className="font-mono font-medium text-zinc-800 dark:text-zinc-200">{run.run_type}</span>
                  {run.commit_sha && (
                    <span className="font-mono text-[11px] text-zinc-500">{run.commit_sha.slice(0, 7)}</span>
                  )}
                </div>
                <span className="px-2 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 font-mono">
                  {run.status}
                </span>
              </Link>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
