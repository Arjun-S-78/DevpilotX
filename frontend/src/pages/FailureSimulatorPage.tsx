import { useCallback, useEffect, useState, type FormEvent } from "react";
import { CheckCircle2, Lock, Play, ShieldAlert, XCircle } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { apiClient } from "../services/api";
import type { Project, ScenarioType, SimulationRun } from "../types/api";

export function FailureSimulatorPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState(searchParams.get("projectId") ?? "");
  const [simulations, setSimulations] = useState<SimulationRun[]>([]);
  const [activeSim, setActiveSim] = useState<SimulationRun | null>(null);

  const [name, setName] = useState("Payment Service Outage Drill");
  const [scenarioType, setScenarioType] = useState<ScenarioType>("service_unavailable");
  const [targetService, setTargetService] = useState("payment");
  const [composePath, setComposePath] = useState("");
  const [latencyMs, setLatencyMs] = useState(1500);
  const [timeoutSeconds, setTimeoutSeconds] = useState(15);
  const [memoryMb, setMemoryMb] = useState(256);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .get<Project[]>("/projects")
      .then((res) => {
        setProjects(res.data);
        setSelectedProjectId((prev) => prev || (res.data[0]?.id ?? ""));
      })
      .catch(() => setError("Failed to load projects."));
  }, []);

  const loadSimulations = useCallback(async (selectFirstIfEmpty = false) => {
    if (!selectedProjectId) {
      setSimulations([]);
      return;
    }
    try {
      const res = await apiClient.get<SimulationRun[]>("/simulations", {
        params: { project_id: selectedProjectId },
      });
      setSimulations(res.data);
      if (selectFirstIfEmpty) {
        setActiveSim(res.data[0] ?? null);
      }
    } catch {
      setError("Failed to load simulation runs.");
    }
  }, [selectedProjectId]);

  useEffect(() => {
    void loadSimulations(true);
  }, [loadSimulations]);

  const handlePlanSimulation = async (event: FormEvent) => {
    event.preventDefault();
    if (!selectedProjectId) return;
    setError(null);
    setBusy(true);
    try {
      const res = await apiClient.post<SimulationRun>("/simulations", {
        project_id: selectedProjectId,
        name,
        scenario_type: scenarioType,
        target_service: targetService,
        target_environment: "isolated_sandbox",
        compose_file_path: composePath.trim() || null,
        latency_ms: scenarioType === "network_latency" ? latencyMs : null,
        timeout_seconds: timeoutSeconds,
        memory_limit_mb: memoryMb,
        cpu_limit: 0.5,
      });
      setActiveSim(res.data);
      await loadSimulations();
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        "Failed to plan simulation.";
      setError(detail);
    } finally {
      setBusy(false);
    }
  };

  const handleDecision = async (simId: string, decision: "approve" | "reject") => {
    setError(null);
    setBusy(true);
    try {
      const res = await apiClient.post<SimulationRun>(`/simulations/${simId}/execute`, {
        decision,
        approved: decision === "approve",
      });
      setActiveSim(res.data);
      await loadSimulations();
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        "Simulation execution failed.";
      setError(detail);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">Failure Simulator</h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Approval-gated, sandbox-only Docker Compose failure drills separating static predictions from observed
            failures.
          </p>
        </div>

        <select
          aria-label="Project"
          value={selectedProjectId}
          onChange={(e) => {
            setSelectedProjectId(e.target.value);
            setActiveSim(null);
            setSearchParams(e.target.value ? { projectId: e.target.value } : {});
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

      <div className="rounded-xl border border-amber-300 dark:border-amber-500/40 bg-amber-50 dark:bg-amber-500/10 p-4 text-xs text-amber-900 dark:text-amber-200 flex items-center gap-2.5">
        <Lock className="h-4 w-4 shrink-0" />
        <span>
          Safety Guardrail Active: Simulations run strictly in <code className="font-mono">isolated_sandbox</code> containers with CPU/memory
          caps and timeouts. Production targets are blocked, and explicit human approval is required before execution.
        </span>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-300 dark:border-rose-500/40 bg-rose-50 dark:bg-rose-500/10 p-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      <form
        onSubmit={handlePlanSimulation}
        className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-6 space-y-4"
      >
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <input
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Simulation Name"
            className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          />
          <select
            value={scenarioType}
            onChange={(e) => setScenarioType(e.target.value as ScenarioType)}
            className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          >
            <option value="service_unavailable">Service Unavailable</option>
            <option value="network_latency">Network Latency</option>
            <option value="request_timeout">Request Timeout</option>
            <option value="database_unavailable">Database Unavailable</option>
            <option value="dependency_failure">Dependency Failure</option>
          </select>
          <input
            type="text"
            required
            value={targetService}
            onChange={(e) => setTargetService(e.target.value)}
            placeholder="Target Service (e.g. payment)"
            className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <input
            type="text"
            value={composePath}
            onChange={(e) => setComposePath(e.target.value)}
            placeholder="Optional docker-compose.yml path"
            className="md:col-span-2 rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm font-mono text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          />
          <input
            type="number"
            min={1}
            max={60}
            value={timeoutSeconds}
            onChange={(e) => setTimeoutSeconds(Number(e.target.value))}
            placeholder="Timeout (s)"
            className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm tabular-nums text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          />
          <input
            type="number"
            min={64}
            max={1024}
            value={memoryMb}
            onChange={(e) => setMemoryMb(Number(e.target.value))}
            placeholder="Memory MB"
            className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm tabular-nums text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          />
        </div>

        {scenarioType === "network_latency" && (
          <input
            type="number"
            min={50}
            max={30000}
            value={latencyMs}
            onChange={(e) => setLatencyMs(Number(e.target.value))}
            placeholder="Injected latency (ms)"
            className="w-64 rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm tabular-nums text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          />
        )}

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={!selectedProjectId || busy}
            className="inline-flex items-center gap-2 rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-cyan-600 dark:hover:bg-cyan-500 disabled:opacity-50 text-white px-4 py-2 text-sm font-medium transition-colors"
          >
            <ShieldAlert className="h-4 w-4" />
            {busy ? "Computing Plan..." : "Plan Simulation (Requires Approval)"}
          </button>
        </div>
      </form>

      {simulations.length === 0 && !activeSim ? (
        <div className="rounded-xl border border-dashed border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#111114] p-12 text-center">
          <ShieldAlert className="h-10 w-10 text-zinc-400 mx-auto mb-3" />
          <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">No failure simulations planned</h2>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Plan a controlled failure scenario above to inspect static blast-radius predictions before approving sandbox
            execution.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-3 space-y-2">
            {simulations.map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => setActiveSim(s)}
                className={`w-full text-left rounded-xl border p-4 transition-colors ${
                  activeSim?.id === s.id
                    ? "border-cyan-500 bg-cyan-50/60 dark:bg-cyan-500/10"
                    : "border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] hover:border-zinc-300 dark:hover:border-zinc-700"
                }`}
              >
                <div className="font-semibold text-sm truncate text-zinc-900 dark:text-zinc-100">{s.name}</div>
                <div className="text-xs text-zinc-500 dark:text-zinc-400 mt-1.5 flex items-center justify-between gap-2">
                  <span className="font-mono text-[11px] truncate">{s.scenario_type}</span>
                  <span className="px-1.5 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 text-[10px] uppercase shrink-0">{s.status}</span>
                </div>
              </button>
            ))}
          </div>

          {activeSim && (
            <div className="lg:col-span-9 space-y-5">
              <div className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                  <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-100">{activeSim.name}</h2>
                  <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5 tabular-nums">
                    Target: <code className="font-mono">{activeSim.target_service}</code> · Sandbox: <code className="font-mono">{activeSim.target_environment}</code> ·
                    Limits: {activeSim.memory_limit_mb}MB / {activeSim.cpu_limit} CPU / {activeSim.timeout_seconds}s
                  </p>
                </div>

                {activeSim.approval_status === "pending_approval" && (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleDecision(activeSim.id, "approve")}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white px-3 py-2 text-xs font-medium transition-colors"
                    >
                      <Play className="h-3.5 w-3.5" /> Approve & Execute
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleDecision(activeSim.id, "reject")}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-rose-300 dark:border-rose-500/40 text-rose-600 dark:text-rose-400 px-3 py-2 text-xs font-medium hover:bg-rose-50 dark:hover:bg-rose-500/10 transition-colors"
                    >
                      <XCircle className="h-3.5 w-3.5" /> Reject
                    </button>
                  </div>
                )}
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <section className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">Static Predictions & Assumptions</h3>
                    <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 border border-cyan-500/20">
                      STATIC_INFERRED
                    </span>
                  </div>
                  <div className="text-xs space-y-2 text-zinc-700 dark:text-zinc-300">
                    <div>
                      <span className="text-zinc-500 dark:text-zinc-400">Predicted Impacted Services:</span>{" "}
                      {(activeSim.static_predictions?.predicted_impacted_services ?? []).join(", ") || "None"}
                    </div>
                    <div>
                      <span className="text-zinc-500 dark:text-zinc-400">Predicted Impacted Journeys:</span>{" "}
                      {(activeSim.static_predictions?.predicted_impacted_journeys ?? [])
                        .map((j) => `${j.name} (${j.criticality})`)
                        .join(", ") || "None"}
                    </div>
                    <div className="pt-2 border-t border-zinc-100 dark:border-zinc-800 space-y-1 text-zinc-500 dark:text-zinc-400">
                      <div className="font-medium text-zinc-700 dark:text-zinc-300">Explicit Assumptions:</div>
                      {(activeSim.assumptions ?? []).map((item, idx) => (
                        <div key={idx}>• {item}</div>
                      ))}
                    </div>
                  </div>
                </section>

                <section className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">Observed Runtime Behavior</h3>
                    <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300">
                      {activeSim.observed_results?.executed ? "TEST_VERIFIED" : "NOT EXECUTED"}
                    </span>
                  </div>
                  <div className="text-xs space-y-2 text-zinc-700 dark:text-zinc-300">
                    <div className="flex items-center gap-1.5">
                      <CheckCircle2
                        className={`h-4 w-4 ${
                          activeSim.observed_results?.executed ? "text-emerald-500" : "text-zinc-400"
                        }`}
                      />
                      <span>Mode: <span className="font-mono">{activeSim.execution_mode}</span></span>
                    </div>
                    {activeSim.observed_results?.note && (
                      <p className="text-zinc-500 dark:text-zinc-400">{activeSim.observed_results.note}</p>
                    )}
                    {(activeSim.observed_results?.observed_failures ?? []).map((obs, idx) => (
                      <div key={idx} className="font-mono bg-zinc-50 dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 p-2 rounded">
                        {obs}
                      </div>
                    ))}
                  </div>
                </section>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
