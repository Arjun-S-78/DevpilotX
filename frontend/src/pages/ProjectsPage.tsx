import { useCallback, useEffect, useState, type FormEvent } from "react";
import { FolderGit2, GitBranch, Plus } from "lucide-react";
import { Link } from "react-router-dom";
import { apiClient } from "../services/api";
import type { Criticality, Project } from "../types/api";

const criticalityBadge: Record<Criticality, string> = {
  low: "bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300 border border-zinc-200 dark:border-zinc-700",
  medium: "bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 border border-cyan-500/20",
  high: "bg-amber-500/10 text-amber-700 dark:text-amber-300 border border-amber-500/20",
  critical: "bg-rose-500/10 text-rose-700 dark:text-rose-300 border border-rose-500/20",
};

export function ProjectsPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [criticality, setCriticality] = useState<Criticality>("medium");
  const [defaultBranch, setDefaultBranch] = useState("main");
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  const loadProjects = useCallback(async () => {
    try {
      const response = await apiClient.get<Project[]>("/projects");
      setProjects(response.data);
    } catch {
      setError("Failed to load projects.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadProjects();
  }, [loadProjects]);

  const handleCreate = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setCreating(true);
    try {
      await apiClient.post("/projects", {
        name,
        description: description.trim() || null,
        criticality,
        default_branch: defaultBranch,
      });
      setName("");
      setDescription("");
      setCriticality("medium");
      setDefaultBranch("main");
      setShowForm(false);
      await loadProjects();
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        "Could not create project.";
      setError(detail);
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">Projects</h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Organize repositories, architecture graphs, and ImpactTwin journeys per system.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm((prev) => !prev)}
          className="inline-flex items-center gap-2 rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-cyan-600 dark:hover:bg-cyan-500 text-white px-4 py-2 text-sm font-medium transition-colors self-start"
        >
          <Plus className="h-4 w-4" />
          {showForm ? "Close Form" : "Create Project"}
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-300 dark:border-rose-500/40 bg-rose-50 dark:bg-rose-500/10 p-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      {showForm && (
        <form
          onSubmit={handleCreate}
          className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-6 space-y-4"
        >
          <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">New Project</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label htmlFor="proj-name" className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                Project Name
              </label>
              <input
                id="proj-name"
                type="text"
                required
                minLength={2}
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Customer Checkout Platform"
                className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
              />
            </div>
            <div>
              <label htmlFor="proj-criticality" className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                Criticality
              </label>
              <select
                id="proj-criticality"
                value={criticality}
                onChange={(e) => setCriticality(e.target.value as Criticality)}
                className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </div>
            <div>
              <label htmlFor="proj-branch" className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                Default Branch
              </label>
              <input
                id="proj-branch"
                type="text"
                required
                value={defaultBranch}
                onChange={(e) => setDefaultBranch(e.target.value)}
                className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm font-mono text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
              />
            </div>
          </div>
          <div>
            <label htmlFor="proj-desc" className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1">
              Description
            </label>
            <textarea
              id="proj-desc"
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Core microservices and business journeys monitored for breaking changes."
              className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="rounded-lg border border-zinc-300 dark:border-zinc-700 px-4 py-2 text-sm text-zinc-700 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={creating}
              className="rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-cyan-600 dark:hover:bg-cyan-500 text-white px-4 py-2 text-sm font-medium transition-colors"
            >
              {creating ? "Creating..." : "Create Project"}
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <div className="text-sm text-zinc-500 dark:text-zinc-400">Loading projects...</div>
      ) : projects.length === 0 ? (
        <div className="rounded-xl border border-dashed border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#111114] p-12 text-center">
          <FolderGit2 className="h-10 w-10 text-zinc-400 mx-auto mb-3" />
          <h3 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">No projects yet</h3>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1 max-w-md mx-auto">
            Create your first project to connect a read-only GitHub or local repository and begin mapping architecture.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {projects.map((project) => (
            <Link
              key={project.id}
              to={`/projects/${project.id}`}
              className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5 hover:border-cyan-500/60 dark:hover:border-cyan-500/50 transition-colors block"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="font-semibold text-base text-zinc-900 dark:text-zinc-100">{project.name}</h3>
                  <p className="text-xs text-zinc-500 dark:text-zinc-400 font-mono mt-0.5">{project.slug}</p>
                </div>
                <span
                  className={`px-2 py-0.5 rounded-full text-xs font-medium capitalize ${
                    criticalityBadge[project.criticality]
                  }`}
                >
                  {project.criticality}
                </span>
              </div>
              {project.description && (
                <p className="text-sm text-zinc-600 dark:text-zinc-300 mt-3 line-clamp-2">{project.description}</p>
              )}
              <div className="mt-4 pt-3 border-t border-zinc-100 dark:border-zinc-800 flex items-center gap-4 text-xs text-zinc-500 dark:text-zinc-400 tabular-nums">
                <span className="flex items-center gap-1">
                  <GitBranch className="h-3.5 w-3.5" />
                  {project.repositories.length} repo{project.repositories.length === 1 ? "" : "s"}
                </span>
                <span>{project.analysis_runs_count} analysis runs</span>
                <span className="ml-auto font-mono">{project.default_branch}</span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
