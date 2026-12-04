import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AlertTriangle, CheckSquare, GitCompareArrows, Play, ShieldCheck } from "lucide-react";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useSearchParams } from "react-router-dom";
import { apiClient } from "../services/api";
import type { ChangeAnalysis, Criticality, Project } from "../types/api";

const RISK_COLORS: Record<Criticality, string> = {
  low: "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/20",
  medium: "bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 border border-cyan-500/20",
  high: "bg-amber-500/10 text-amber-700 dark:text-amber-300 border border-amber-500/20",
  critical: "bg-rose-500/10 text-rose-700 dark:text-rose-300 border border-rose-500/20",
};

const SAMPLE_DIFF = `diff --git a/services/payment/main.py b/services/payment/main.py
--- a/services/payment/main.py
+++ b/services/payment/main.py
@@ -6,3 +6,4 @@
 @app.post("/api/payment/process")
 def process_payment(order_id: str) -> dict:
+    # Updated payment validation logic
     return {"paid": True}`;

export function ChangeImpactPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState(searchParams.get("projectId") ?? "");

  const [analyses, setAnalyses] = useState<ChangeAnalysis[]>([]);
  const [activeAnalysis, setActiveAnalysis] = useState<ChangeAnalysis | null>(null);

  const [title, setTitle] = useState("Payment Service Change Analysis");
  const [analysisType, setAnalysisType] = useState<"diff" | "commit" | "branch_compare" | "pull_request">("diff");
  const [repoId, setRepoId] = useState("");
  const [diffText, setDiffText] = useState(SAMPLE_DIFF);
  const [commitSha, setCommitSha] = useState("HEAD");
  const [baseRef, setBaseRef] = useState("main");
  const [headRef, setHeadRef] = useState("HEAD");
  const [includeAiSummary, setIncludeAiSummary] = useState(false);

  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .get<Project[]>("/projects")
      .then((res) => {
        setProjects(res.data);
        if (res.data.length > 0) {
          setSelectedProjectId((prevProj) => {
            const chosenProj = prevProj || res.data[0].id;
            const projObj = res.data.find((p) => p.id === chosenProj) ?? res.data[0];
            setRepoId((prevRepo) => prevRepo || (projObj.repositories[0]?.id ?? ""));
            return chosenProj;
          });
        }
      })
      .catch(() => setError("Failed to load projects."));
  }, []);

  const activeProject = projects.find((p) => p.id === selectedProjectId);

  const selectAnalysisDetail = useCallback(async (analysisId: string) => {
    try {
      const res = await apiClient.get<ChangeAnalysis>(`/analysis/${analysisId}`);
      setActiveAnalysis(res.data);
    } catch {
      setError("Failed to load analysis findings.");
    }
  }, []);

  const loadAnalyses = useCallback(
    async (selectFirst = false) => {
      if (!selectedProjectId) {
        setAnalyses([]);
        return;
      }
      try {
        const res = await apiClient.get<ChangeAnalysis[]>("/analysis", {
          params: { project_id: selectedProjectId },
        });
        setAnalyses(res.data);
        if (selectFirst) {
          if (res.data.length > 0) {
            await selectAnalysisDetail(res.data[0].id);
          } else {
            setActiveAnalysis(null);
          }
        }
      } catch {
        setError("Failed to load change impact history.");
      }
    },
    [selectedProjectId, selectAnalysisDetail]
  );

  useEffect(() => {
    void loadAnalyses(true);
  }, [loadAnalyses]);

  const handleGenerateDiffFromProject = async () => {
    if (!selectedProjectId) return;
    try {
      const res = await apiClient.get<Array<{ file_path: string; line_number: number; name: string; signature: string | null }>>(
        "/symbols",
        { params: { project_id: selectedProjectId, limit: 25 } }
      );
      const target = res.data.find((s) => s.signature && s.file_path.endsWith(".py")) ?? res.data[0];
      if (!target) {
        setError("Ingest a repository in this project first to generate a diff from its symbols.");
        return;
      }
      const line = Math.max(1, target.line_number);
      setTitle(`Change in ${target.name} (${target.file_path})`);
      setDiffText(
        `diff --git a/${target.file_path} b/${target.file_path}\n--- a/${target.file_path}\n+++ b/${target.file_path}\n@@ -${line},2 +${line},3 @@\n ${target.signature ?? `def ${target.name}():`}\n+    # Simulated code modification for impact check`
      );
      setError(null);
    } catch {
      setError("Failed to inspect project symbols.");
    }
  };

  const handleRunAnalysis = async (event: FormEvent) => {
    event.preventDefault();
    if (!selectedProjectId) return;
    setError(null);
    setRunning(true);
    try {
      const res = await apiClient.post<ChangeAnalysis>("/analysis", {
        project_id: selectedProjectId,
        repository_id: repoId || null,
        title,
        analysis_type: analysisType,
        diff_text: analysisType === "diff" ? diffText : null,
        commit_sha: analysisType === "commit" ? commitSha : null,
        base_ref: analysisType === "branch_compare" || analysisType === "pull_request" ? baseRef : null,
        head_ref: analysisType === "branch_compare" || analysisType === "pull_request" ? headRef : null,
        include_ai_summary: includeAiSummary,
      });
      setActiveAnalysis(res.data);
      await loadAnalyses();
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        "Change impact analysis failed.";
      setError(detail);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">Change Impact Analysis</h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Predict affected APIs, services, ImpactTwin business journeys, test gaps, and explainable risk scores.
          </p>
        </div>

        <select
          aria-label="Project"
          value={selectedProjectId}
          onChange={(e) => {
            const pid = e.target.value;
            setSelectedProjectId(pid);
            setActiveAnalysis(null);
            const proj = projects.find((p) => p.id === pid);
            setRepoId(proj?.repositories[0]?.id ?? "");
            setSearchParams(pid ? { projectId: pid } : {});
          }}
          className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#111114] px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
        >
          <option value="">Select project...</option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-300 dark:border-rose-500/40 bg-rose-50 dark:bg-rose-500/10 p-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      <form
        onSubmit={handleRunAnalysis}
        className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-6 space-y-4"
      >
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <input
            type="text"
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Analysis title"
            className="md:col-span-2 rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          />
          <select
            value={analysisType}
            onChange={(e) =>
              setAnalysisType(e.target.value as "diff" | "commit" | "branch_compare" | "pull_request")
            }
            className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          >
            <option value="diff">Unified Git Diff</option>
            <option value="commit">Git Commit</option>
            <option value="branch_compare">Branch Comparison</option>
            <option value="pull_request">Pull Request</option>
          </select>
          <select
            value={repoId}
            onChange={(e) => setRepoId(e.target.value)}
            className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          >
            <option value="">Optional repository...</option>
            {(activeProject?.repositories ?? []).map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
          </select>
        </div>

        {analysisType === "diff" && (
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs text-zinc-500 dark:text-zinc-400">Unified Git Diff</span>
              <button
                type="button"
                onClick={() => void handleGenerateDiffFromProject()}
                className="text-xs text-cyan-600 dark:text-cyan-400 hover:underline font-medium"
              >
                Generate sample diff from project symbol
              </button>
            </div>
            <textarea
              rows={6}
              value={diffText}
              onChange={(e) => setDiffText(e.target.value)}
              placeholder="Paste unified git diff here..."
              className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-950 p-3 font-mono text-xs text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
            />
          </div>
        )}

        {analysisType === "commit" && (
          <input
            type="text"
            value={commitSha}
            onChange={(e) => setCommitSha(e.target.value)}
            placeholder="Commit SHA or HEAD"
            className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm font-mono text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          />
        )}

        {(analysisType === "branch_compare" || analysisType === "pull_request") && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              type="text"
              value={baseRef}
              onChange={(e) => setBaseRef(e.target.value)}
              placeholder="Base ref (e.g. main)"
              className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm font-mono text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
            />
            <input
              type="text"
              value={headRef}
              onChange={(e) => setHeadRef(e.target.value)}
              placeholder="Head ref (e.g. feature/payment-v2)"
              className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm font-mono text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
            />
          </div>
        )}

        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <label className="inline-flex items-center gap-2 text-xs text-zinc-600 dark:text-zinc-300">
            <input
              type="checkbox"
              checked={includeAiSummary}
              onChange={(e) => setIncludeAiSummary(e.target.checked)}
              className="accent-cyan-500"
            />
            Include optional AI explanation summary (strictly labeled AI_SUGGESTED)
          </label>
          <button
            type="submit"
            disabled={!selectedProjectId || running}
            className="inline-flex items-center gap-2 rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-cyan-600 dark:hover:bg-cyan-500 disabled:opacity-50 text-white px-4 py-2 text-sm font-medium self-start transition-colors"
          >
            <Play className="h-4 w-4" />
            {running ? "Analyzing Impact..." : "Run Change Impact Analysis"}
          </button>
        </div>
      </form>

      {analyses.length === 0 && !activeAnalysis ? (
        <div className="rounded-xl border border-dashed border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#111114] p-12 text-center">
          <GitCompareArrows className="h-10 w-10 text-zinc-400 mx-auto mb-3" />
          <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">No change analyses run yet</h2>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Submit a unified diff, commit, or branch comparison above to compute an evidence-backed risk report.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-3 space-y-2">
            {analyses.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => void selectAnalysisDetail(item.id)}
                className={`w-full text-left rounded-xl border p-4 transition-colors ${
                  activeAnalysis?.id === item.id
                    ? "border-cyan-500 bg-cyan-50/60 dark:bg-cyan-500/10"
                    : "border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] hover:border-zinc-300 dark:hover:border-zinc-700"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-sm truncate text-zinc-900 dark:text-zinc-100">{item.title}</span>
                  <span className={`text-[11px] font-semibold px-2 py-0.5 rounded-full tabular-nums ${RISK_COLORS[item.risk_category]}`}>
                    {Math.round(item.risk_score)}
                  </span>
                </div>
                <div className="text-xs text-zinc-500 dark:text-zinc-400 mt-1.5 tabular-nums">
                  {item.modified_files.length} files · {item.affected_journeys.length} journeys
                </div>
              </button>
            ))}
          </div>

          {activeAnalysis && (
            <div className="lg:col-span-9 space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5">
                  <div className="text-xs text-zinc-500 dark:text-zinc-400">Explainable Risk Score</div>
                  <div className="mt-2 flex items-baseline gap-3">
                    <span className="text-4xl font-bold tabular-nums text-zinc-900 dark:text-zinc-100">{activeAnalysis.risk_score}</span>
                    <span className="text-sm text-zinc-500 dark:text-zinc-400">/ 100</span>
                    <span
                      className={`ml-auto px-2.5 py-0.5 rounded-full text-xs font-semibold uppercase ${
                        RISK_COLORS[activeAnalysis.risk_category]
                      }`}
                    >
                      {activeAnalysis.risk_category}
                    </span>
                  </div>
                  <div className="text-xs text-zinc-500 dark:text-zinc-400 mt-2 tabular-nums">
                    Confidence: {Math.round(activeAnalysis.confidence * 100)}%
                  </div>
                </div>

                <div className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5 md:col-span-2">
                  <div className="text-xs font-semibold text-zinc-500 dark:text-zinc-400 mb-2">
                    Weighted Risk Factor Contributions
                  </div>
                  <div className="h-36">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={activeAnalysis.risk_factors.map((rf) => ({
                          name: rf.name.replace("Business ", "").replace(" Information", ""),
                          contribution: rf.weighted_contribution,
                        }))}
                      >
                        <XAxis dataKey="name" tick={{ fontSize: 10, fill: "#71717a" }} />
                        <YAxis tick={{ fontSize: 10, fill: "#71717a" }} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#18181b",
                            borderColor: "#27272a",
                            borderRadius: "8px",
                            fontSize: "12px",
                            color: "#f4f4f5",
                          }}
                        />
                        <Bar dataKey="contribution" fill="#06b6d4" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>

              {activeAnalysis.ai_summary && (
                <div className="rounded-xl border border-cyan-500/30 bg-cyan-50/70 dark:bg-cyan-500/10 p-4 text-xs text-cyan-900 dark:text-cyan-200">
                  {activeAnalysis.ai_summary}
                </div>
              )}

              <div className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5 space-y-3">
                <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">Risk Factor Transparency</h2>
                <div className="space-y-2 text-xs">
                  {activeAnalysis.risk_factors.map((rf) => (
                    <div
                      key={rf.name}
                      className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-lg bg-zinc-50 dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 p-3"
                    >
                      <div>
                        <span className="font-semibold text-zinc-900 dark:text-zinc-100">{rf.name}</span>{" "}
                        <span className="text-zinc-500 dark:text-zinc-400 tabular-nums">
                          (Base {Math.round(rf.weight * 100)}% → Normalized {Math.round(rf.normalized_weight * 100)}%)
                        </span>
                        <p className="text-zinc-500 dark:text-zinc-400 mt-0.5">{rf.explanation}</p>
                      </div>
                      <span className="font-mono font-semibold shrink-0 tabular-nums text-zinc-900 dark:text-zinc-100">
                        {rf.available ? `+${rf.weighted_contribution}` : "Unavailable"}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <section className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5 space-y-3">
                  <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">Affected Business Journeys</h2>
                  {activeAnalysis.affected_journeys.length === 0 ? (
                    <p className="text-xs text-zinc-500 dark:text-zinc-400">No ImpactTwin journeys impacted by this change.</p>
                  ) : (
                    <div className="space-y-2.5">
                      {activeAnalysis.affected_journeys.map((j) => (
                        <div key={j.journey_id} className="rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-950/50 p-3">
                          <div className="flex items-center justify-between">
                            <span className="font-medium text-sm text-zinc-900 dark:text-zinc-100">{j.name}</span>
                            <span className={`text-[11px] px-2 py-0.5 rounded-full ${RISK_COLORS[j.criticality]}`}>
                              {j.criticality}
                            </span>
                          </div>
                          <div className="mt-1.5 text-xs text-zinc-500 dark:text-zinc-400">
                            Impacted steps: {j.affected_steps.map((s) => s.name).join(", ")}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </section>

                <section className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5 space-y-3">
                  <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">Recommended Verification Tests</h2>
                  {activeAnalysis.recommended_tests.length === 0 ? (
                    <p className="text-xs text-zinc-500 dark:text-zinc-400">No additional verification actions flagged.</p>
                  ) : (
                    <div className="space-y-2">
                      {activeAnalysis.recommended_tests.map((rec, idx) => (
                        <div key={idx} className="flex items-start gap-2 text-xs rounded-lg bg-zinc-50 dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 p-2.5">
                          <CheckSquare className="h-4 w-4 text-cyan-500 shrink-0 mt-0.5" />
                          <div>
                            <div className="font-medium text-zinc-900 dark:text-zinc-100">{rec.action}</div>
                            <div className="text-zinc-500 dark:text-zinc-400">{rec.reason}</div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </section>
              </div>

              {activeAnalysis.unresolved_dependencies.length > 0 && (
                <div className="rounded-xl border border-amber-300 dark:border-amber-500/40 bg-amber-50 dark:bg-amber-500/10 p-4 text-xs text-amber-800 dark:text-amber-300 space-y-1">
                  <div className="font-semibold flex items-center gap-1.5">
                    <AlertTriangle className="h-4 w-4" /> Unresolved Dependencies
                  </div>
                  {activeAnalysis.unresolved_dependencies.map((dep, idx) => (
                    <div key={idx} className="font-mono">
                      {dep.target} ({dep.file_path}:{dep.line_number})
                    </div>
                  ))}
                </div>
              )}

              <section className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5 space-y-3">
                <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100 tabular-nums">Supporting Evidence Findings ({activeAnalysis.findings?.length ?? 0})</h2>
                <div className="divide-y divide-zinc-100 dark:divide-zinc-800">
                  {(activeAnalysis.findings ?? []).map((finding) => (
                    <div key={finding.id} className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                      <div>
                        <div className="font-medium text-sm text-zinc-900 dark:text-zinc-100">{finding.title}</div>
                        <p className="text-xs text-zinc-500 dark:text-zinc-400">{finding.description}</p>
                        {finding.file_path && (
                          <div className="text-[11px] font-mono text-zinc-400 mt-0.5">
                            {finding.file_path}
                            {finding.line_number ? `:${finding.line_number}` : ""} · {finding.evidence_source}
                          </div>
                        )}
                      </div>
                      <span className="inline-flex items-center gap-1 text-xs px-2.5 py-0.5 rounded-full bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 border border-cyan-500/20 shrink-0 self-start tabular-nums">
                        <ShieldCheck className="h-3.5 w-3.5" />
                        {finding.analysis_method} ({Math.round(finding.confidence * 100)}%)
                      </span>
                    </div>
                  ))}
                </div>
              </section>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
