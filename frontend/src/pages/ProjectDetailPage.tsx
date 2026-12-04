import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ArrowLeft, GitBranch, Lock, Play, Save, SearchCode, Settings2, Trash2 } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { apiClient } from "../services/api";
import type { Criticality, ProjectDetail, RepoProvider, RepositoryIngestResponse } from "../types/api";

export function ProjectDetailPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const [project, setProject] = useState<ProjectDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [repoName, setRepoName] = useState("");
  const [provider, setProvider] = useState<RepoProvider>("github");
  const [repoUrl, setRepoUrl] = useState("");
  const [localPath, setLocalPath] = useState("");
  const [branch, setBranch] = useState("main");
  const [connecting, setConnecting] = useState(false);
  const [ingestingRepoId, setIngestingRepoId] = useState<string | null>(null);
  const [ingestResult, setIngestResult] = useState<RepositoryIngestResponse | null>(null);

  const [showSettings, setShowSettings] = useState(false);
  const [editName, setEditName] = useState("");
  const [editDescription, setEditDescription] = useState("");
  const [editCriticality, setEditCriticality] = useState<Criticality>("medium");
  const [editBranch, setEditBranch] = useState("main");
  const [savingSettings, setSavingSettings] = useState(false);

  const loadProject = useCallback(async () => {
    if (!projectId) return;
    try {
      const response = await apiClient.get<ProjectDetail>(`/projects/${projectId}`);
      setProject(response.data);
      setEditName(response.data.name);
      setEditDescription(response.data.description ?? "");
      setEditCriticality(response.data.criticality);
      setEditBranch(response.data.default_branch);
    } catch {
      setError("Project not found or inaccessible.");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    void loadProject();
  }, [loadProject]);

  const handleConnectRepo = async (event: FormEvent) => {
    event.preventDefault();
    if (!projectId) return;
    setError(null);
    setConnecting(true);
    try {
      await apiClient.post("/repositories/connect", {
        project_id: projectId,
        name: repoName,
        provider,
        repo_url: provider === "local" ? null : repoUrl,
        local_path: provider === "local" ? localPath : null,
        default_branch: branch,
      });
      setRepoName("");
      setRepoUrl("");
      setLocalPath("");
      await loadProject();
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        "Failed to connect repository.";
      setError(detail);
    } finally {
      setConnecting(false);
    }
  };

  const handleDeleteProject = async () => {
    if (!projectId) return;
    try {
      await apiClient.delete(`/projects/${projectId}`);
      navigate("/projects");
    } catch {
      setError("Failed to delete project.");
    }
  };

  const handleIngestRepo = async (repoId: string) => {
    setError(null);
    setIngestResult(null);
    setIngestingRepoId(repoId);
    try {
      const response = await apiClient.post<RepositoryIngestResponse>(`/repositories/${repoId}/ingest`);
      setIngestResult(response.data);
      await loadProject();
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        "Repository ingestion failed.";
      setError(detail);
    } finally {
      setIngestingRepoId(null);
    }
  };

  const handleRemoveRepo = async (repoId: string) => {
    setError(null);
    try {
      await apiClient.delete(`/repositories/${repoId}`);
      await loadProject();
    } catch {
      setError("Failed to disconnect repository.");
    }
  };

  const handleSaveProjectSettings = async (event: FormEvent) => {
    event.preventDefault();
    if (!projectId) return;
    setSavingSettings(true);
    setError(null);
    try {
      await apiClient.patch(`/projects/${projectId}`, {
        name: editName,
        description: editDescription.trim() || null,
        criticality: editCriticality,
        default_branch: editBranch,
      });
      setShowSettings(false);
      await loadProject();
    } catch {
      setError("Failed to update project settings.");
    } finally {
      setSavingSettings(false);
    }
  };

  if (loading) {
    return <div className="text-sm text-slate-500">Loading project details...</div>;
  }

  if (!project) {
    return (
      <div className="space-y-4">
        <div className="rounded-lg border border-rose-300 bg-rose-50 dark:bg-rose-500/10 p-4 text-sm text-rose-700 dark:text-rose-300">
          {error ?? "Project not found."}
        </div>
        <Link to="/projects" className="text-sm text-cyan-600 dark:text-cyan-400 hover:underline">
          Back to Projects
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <Link
            to="/projects"
            className="inline-flex items-center gap-1.5 text-xs text-zinc-500 dark:text-zinc-400 hover:text-cyan-600 dark:hover:text-cyan-400 mb-2 transition-colors"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Projects
          </Link>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">{project.name}</h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            {project.description ?? "No description provided."}
          </p>
        </div>

        <div className="flex items-center gap-2 self-start">
          <button
            type="button"
            onClick={() => setShowSettings((prev) => !prev)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#111114] px-3 py-2 text-sm text-zinc-700 dark:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-colors"
          >
            <Settings2 className="h-4 w-4" /> Project Settings
          </button>
          <button
            type="button"
            onClick={handleDeleteProject}
            className="inline-flex items-center gap-1.5 rounded-lg border border-rose-300 dark:border-rose-500/40 text-rose-600 dark:text-rose-400 px-3 py-2 text-sm hover:bg-rose-50 dark:hover:bg-rose-500/10 transition-colors"
          >
            <Trash2 className="h-4 w-4" /> Delete Project
          </button>
        </div>
      </div>

      {showSettings && (
        <form
          onSubmit={handleSaveProjectSettings}
          className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-6 space-y-4"
        >
          <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">Project Settings</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <input
              type="text"
              required
              value={editName}
              onChange={(e) => setEditName(e.target.value)}
              placeholder="Project Name"
              className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
            />
            <select
              value={editCriticality}
              onChange={(e) => setEditCriticality(e.target.value as Criticality)}
              className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
            >
              <option value="low">Low Criticality</option>
              <option value="medium">Medium Criticality</option>
              <option value="high">High Criticality</option>
              <option value="critical">Critical</option>
            </select>
            <input
              type="text"
              required
              value={editBranch}
              onChange={(e) => setEditBranch(e.target.value)}
              placeholder="Default Branch"
              className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm font-mono text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
            />
          </div>
          <textarea
            rows={2}
            value={editDescription}
            onChange={(e) => setEditDescription(e.target.value)}
            placeholder="Project description"
            className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowSettings(false)}
              className="rounded-lg border border-zinc-300 dark:border-zinc-700 px-4 py-2 text-sm text-zinc-700 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={savingSettings}
              className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-cyan-600 dark:hover:bg-cyan-500 text-white px-4 py-2 text-sm font-medium transition-colors"
            >
              <Save className="h-4 w-4" /> {savingSettings ? "Saving..." : "Save Settings"}
            </button>
          </div>
        </form>
      )}

      {error && (
        <div className="rounded-lg border border-rose-300 dark:border-rose-500/40 bg-rose-50 dark:bg-rose-500/10 p-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">Connect Repository</h2>
            <span className="inline-flex items-center gap-1 text-xs text-emerald-600 dark:text-emerald-400 font-medium">
              <Lock className="h-3.5 w-3.5" /> Read-Only Access
            </span>
          </div>

          <form onSubmit={handleConnectRepo} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="repo-name" className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                  Repository Name
                </label>
                <input
                  id="repo-name"
                  type="text"
                  required
                  value={repoName}
                  onChange={(e) => setRepoName(e.target.value)}
                  placeholder="payment-service"
                  className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
                />
              </div>
              <div>
                <label htmlFor="repo-provider" className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                  Provider
                </label>
                <select
                  id="repo-provider"
                  value={provider}
                  onChange={(e) => setProvider(e.target.value as RepoProvider)}
                  className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
                >
                  <option value="github">GitHub (HTTPS Read-Only)</option>
                  <option value="git">Git URL</option>
                  <option value="local">Local Directory</option>
                </select>
              </div>
            </div>

            {provider === "local" ? (
              <div>
                <label htmlFor="repo-local-path" className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                  Local Directory Path
                </label>
                <input
                  id="repo-local-path"
                  type="text"
                  required
                  value={localPath}
                  onChange={(e) => setLocalPath(e.target.value)}
                  placeholder="D:\repos\sample-ecommerce"
                  className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm font-mono text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
                />
              </div>
            ) : (
              <div>
                <label htmlFor="repo-url" className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                  Repository HTTPS URL
                </label>
                <input
                  id="repo-url"
                  type="url"
                  required
                  value={repoUrl}
                  onChange={(e) => setRepoUrl(e.target.value)}
                  placeholder="https://github.com/org/repo.git"
                  className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm font-mono text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
                />
              </div>
            )}

            <div>
              <label htmlFor="repo-branch" className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                Default Branch
              </label>
              <input
                id="repo-branch"
                type="text"
                required
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm font-mono text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
              />
            </div>

            <button
              type="submit"
              disabled={connecting}
              className="rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-cyan-600 dark:hover:bg-cyan-500 text-white px-4 py-2 text-sm font-medium transition-colors"
            >
              {connecting ? "Connecting..." : "Connect Repository"}
            </button>
          </form>
        </section>

        <section className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-6 space-y-4">
          <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">Connected Repositories</h2>
          {project.repositories.length === 0 ? (
            <div className="rounded-lg border border-dashed border-zinc-300 dark:border-zinc-700 p-8 text-center text-sm text-zinc-500 dark:text-zinc-400">
              No repositories connected to this project yet.
            </div>
          ) : (
            <div className="space-y-3">
              {ingestResult && (
                <div className="rounded-lg border border-emerald-300 dark:border-emerald-500/40 bg-emerald-50 dark:bg-emerald-500/10 p-3 text-xs text-emerald-800 dark:text-emerald-300 flex items-center justify-between gap-2 tabular-nums">
                  <span>
                    Ingestion complete: {ingestResult.files_scanned} files, {ingestResult.total_symbols} symbols,{" "}
                    {ingestResult.total_endpoints} endpoints.
                  </span>
                  <Link
                    to={`/explorer?projectId=${project.id}&repoId=${ingestResult.repository_id}`}
                    className="font-semibold underline shrink-0"
                  >
                    Open Explorer
                  </Link>
                </div>
              )}

              {project.repositories.map((repo) => (
                <div
                  key={repo.id}
                  className="rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-950/50 p-4 space-y-3"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <GitBranch className="h-4 w-4 text-cyan-500 shrink-0" />
                        <span className="font-medium text-sm text-zinc-900 dark:text-zinc-100">{repo.name}</span>
                        <span className="text-[11px] font-mono px-1.5 py-0.5 rounded bg-zinc-200/70 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300">
                          {repo.provider}
                        </span>
                      </div>
                      <p className="text-xs text-zinc-500 dark:text-zinc-400 font-mono truncate mt-1">
                        {repo.repo_url ?? repo.local_path}
                      </p>
                      {repo.status_message && (
                        <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">{repo.status_message}</p>
                      )}
                      {repo.last_commit_sha && (
                        <p className="text-[11px] font-mono text-zinc-400 mt-1">
                          HEAD: {repo.last_commit_sha.slice(0, 12)}
                        </p>
                      )}
                    </div>
                    <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/20 shrink-0">
                      {repo.connection_status}
                    </span>
                  </div>

                  <div className="flex items-center gap-2 pt-2 border-t border-zinc-200/70 dark:border-zinc-800">
                    <button
                      type="button"
                      disabled={ingestingRepoId === repo.id}
                      onClick={() => handleIngestRepo(repo.id)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-cyan-600 dark:hover:bg-cyan-500 disabled:opacity-50 text-white px-3 py-1.5 text-xs font-medium transition-colors"
                    >
                      <Play className="h-3.5 w-3.5" />
                      {ingestingRepoId === repo.id ? "Ingesting..." : "Run Ingestion"}
                    </button>
                    <Link
                      to={`/explorer?projectId=${project.id}&repoId=${repo.id}`}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 dark:border-zinc-700 px-3 py-1.5 text-xs font-medium text-zinc-700 dark:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-colors"
                    >
                      <SearchCode className="h-3.5 w-3.5" />
                      Explore Code
                    </Link>
                    <button
                      type="button"
                      onClick={() => handleRemoveRepo(repo.id)}
                      title="Disconnect repository"
                      className="ml-auto p-1.5 rounded-lg text-zinc-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-500/10 transition-colors"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      <section className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-6">
        <h2 className="text-base font-semibold mb-4 text-zinc-900 dark:text-zinc-100">Analysis History</h2>
        {project.analysis_runs.length === 0 ? (
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            No repository ingestion or change impact runs executed for this project yet.
          </p>
        ) : (
          <div className="divide-y divide-zinc-200 dark:divide-zinc-800">
            {project.analysis_runs.map((run) => (
              <div key={run.id} className="py-3 flex items-center justify-between text-sm">
                <span className="font-mono text-xs text-zinc-800 dark:text-zinc-200">{run.run_type}</span>
                <span className="text-xs px-2 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 font-medium">{run.status}</span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
