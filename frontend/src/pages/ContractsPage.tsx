import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AlertOctagon, AlertTriangle, CheckCircle2, Play, ShieldCheck } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { apiClient } from "../services/api";
import type { ContractTest, Project } from "../types/api";

const SAMPLE_BASE_SPEC = `openapi: 3.0.3
info:
  title: Payment API
  version: 1.0.0
paths:
  /api/payment/process:
    post:
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [order_id, amount]
              properties:
                order_id: { type: string }
                amount: { type: number }
      responses:
        "200":
          description: Payment processed
          content:
            application/json:
              schema:
                type: object
                required: [transaction_id]
                properties:
                  transaction_id: { type: string }`;

const SAMPLE_TARGET_SPEC = `openapi: 3.0.3
info:
  title: Payment API
  version: 2.0.0
paths:
  /api/payment/process:
    post:
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [order_id, amount, currency]
              properties:
                order_id: { type: string }
                amount: { type: string }
                currency: { type: string }
      responses:
        "200":
          description: Payment processed
          content:
            application/json:
              schema:
                type: object
                properties:
                  status: { type: string }`;

export function ContractsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState(searchParams.get("projectId") ?? "");

  const [contracts, setContracts] = useState<ContractTest[]>([]);
  const [activeContract, setActiveContract] = useState<ContractTest | null>(null);
  const [mode, setMode] = useState<"compare" | "ingest">("compare");

  const [name, setName] = useState("Payment API v1 vs v2");
  const [serviceName, setServiceName] = useState("payment");
  const [baseSpec, setBaseSpec] = useState(SAMPLE_BASE_SPEC);
  const [targetSpec, setTargetSpec] = useState(SAMPLE_TARGET_SPEC);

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

  const loadContracts = useCallback(
    async (selectFirst = false) => {
      if (!selectedProjectId) {
        setContracts([]);
        return;
      }
      try {
        const res = await apiClient.get<ContractTest[]>("/contracts", {
          params: { project_id: selectedProjectId },
        });
        setContracts(res.data);
        if (selectFirst) {
          setActiveContract(res.data[0] ?? null);
        }
      } catch {
        setError("Failed to load API contracts.");
      }
    },
    [selectedProjectId]
  );

  useEffect(() => {
    void loadContracts(true);
  }, [loadContracts]);

  const handleDraftFromEndpoints = async () => {
    const project = projects.find((p) => p.id === selectedProjectId);
    const repo = project?.repositories[0];
    if (!repo) {
      setError("Connect and ingest a repository in this project first.");
      return;
    }
    try {
      const res = await apiClient.get<Array<{ http_method: string; path: string; handler_name: string }>>(
        `/repositories/${repo.id}/endpoints`
      );
      if (res.data.length === 0) {
        setError("No FastAPI endpoints discovered in this repository yet.");
        return;
      }
      const pathLines: string[] = [];
      const grouped: Record<string, Array<{ http_method: string; handler_name: string }>> = {};
      for (const ep of res.data.slice(0, 12)) {
        grouped[ep.path] = grouped[ep.path] ?? [];
        grouped[ep.path].push({ http_method: ep.http_method.toLowerCase(), handler_name: ep.handler_name });
      }
      for (const [epPath, ops] of Object.entries(grouped)) {
        pathLines.push(`  ${epPath}:`);
        for (const op of ops) {
          pathLines.push(`    ${op.http_method}:`);
          pathLines.push(`      summary: ${op.handler_name}`);
          pathLines.push(`      responses:`);
          pathLines.push(`        "200":`);
          pathLines.push(`          description: Success`);
        }
      }
      const drafted = `openapi: 3.0.3\ninfo:\n  title: ${project?.name ?? "Service"} API\n  version: 1.0.0\npaths:\n${pathLines.join("\n")}`;
      setBaseSpec(drafted);
      setTargetSpec(drafted);
      setName(`${project?.name ?? "Project"} Contract Baseline`);
      setError(null);
    } catch {
      setError("Failed to load endpoints for OpenAPI drafting.");
    }
  };

  const handleCompare = async (event: FormEvent) => {
    event.preventDefault();
    if (!selectedProjectId) return;
    setError(null);
    setBusy(true);
    try {
      const endpoint = mode === "ingest" ? "/contracts" : "/contracts/compare";
      const body =
        mode === "ingest"
          ? {
              project_id: selectedProjectId,
              name,
              service_name: serviceName.trim() || null,
              spec_text: targetSpec,
            }
          : {
              project_id: selectedProjectId,
              name,
              service_name: serviceName.trim() || null,
              base_spec_text: baseSpec,
              target_spec_text: targetSpec,
            };
      const res = await apiClient.post<ContractTest>(endpoint, body);
      setActiveContract(res.data);
      await loadContracts(false);
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        "Contract operation failed.";
      setError(detail);
    } finally {
      setBusy(false);
    }
  };

  const handleRunTests = async (contractId: string) => {
    setError(null);
    setBusy(true);
    try {
      const res = await apiClient.post<ContractTest>("/contracts/tests", {
        contract_id: contractId,
        timeout_seconds: 10,
      });
      setActiveContract(res.data);
      await loadContracts();
    } catch {
      setError("Contract test execution failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">API Contract Intelligence</h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Compare OpenAPI specifications, detect breaking schema changes, map consumers, and run isolated contract
            verification.
          </p>
        </div>

        <select
          aria-label="Project"
          value={selectedProjectId}
          onChange={(e) => {
            setSelectedProjectId(e.target.value);
            setActiveContract(null);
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

      {error && (
        <div className="rounded-lg border border-rose-300 dark:border-rose-500/40 bg-rose-50 dark:bg-rose-500/10 p-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      <form
        onSubmit={handleCompare}
        className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-6 space-y-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setMode("compare")}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                mode === "compare"
                  ? "bg-zinc-900 text-white dark:bg-cyan-600"
                  : "bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300"
              }`}
            >
              Compare Two Specs
            </button>
            <button
              type="button"
              onClick={() => setMode("ingest")}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                mode === "ingest"
                  ? "bg-zinc-900 text-white dark:bg-cyan-600"
                  : "bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300"
              }`}
            >
              Ingest Single Spec
            </button>
          </div>
          <button
            type="button"
            onClick={() => void handleDraftFromEndpoints()}
            className="text-xs text-cyan-600 dark:text-cyan-400 hover:underline font-medium"
          >
            Auto-draft OpenAPI spec from project endpoints
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <input
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Comparison Name"
            className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          />
          <input
            type="text"
            value={serviceName}
            onChange={(e) => setServiceName(e.target.value)}
            placeholder="Service Name (optional)"
            className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          />
        </div>

        <div className={`grid grid-cols-1 ${mode === "compare" ? "lg:grid-cols-2" : ""} gap-4`}>
          {mode === "compare" && (
            <div>
              <label className="block text-xs font-medium text-zinc-500 dark:text-zinc-400 mb-1">Base OpenAPI Spec (YAML or JSON)</label>
              <textarea
                rows={10}
                value={baseSpec}
                onChange={(e) => setBaseSpec(e.target.value)}
                className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-950 p-3 font-mono text-xs text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
              />
            </div>
          )}
          <div>
            <label className="block text-xs font-medium text-zinc-500 dark:text-zinc-400 mb-1">
              {mode === "compare" ? "Target OpenAPI Spec (YAML or JSON)" : "OpenAPI Spec (YAML or JSON)"}
            </label>
            <textarea
              rows={10}
              value={targetSpec}
              onChange={(e) => setTargetSpec(e.target.value)}
              className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-950 p-3 font-mono text-xs text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
            />
          </div>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={!selectedProjectId || busy}
            className="inline-flex items-center gap-2 rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-cyan-600 dark:hover:bg-cyan-500 disabled:opacity-50 text-white px-4 py-2 text-sm font-medium transition-colors"
          >
            <ShieldCheck className="h-4 w-4" />
            {busy
              ? "Processing..."
              : mode === "ingest"
                ? "Ingest OpenAPI Spec"
                : "Compare OpenAPI Specs"}
          </button>
        </div>
      </form>

      {contracts.length === 0 && !activeContract ? (
        <div className="rounded-xl border border-dashed border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#111114] p-12 text-center">
          <ShieldCheck className="h-10 w-10 text-zinc-400 mx-auto mb-3" />
          <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">No contract comparisons yet</h2>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Compare base and target OpenAPI specs above to detect breaking API changes before deployment.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-3 space-y-2">
            {contracts.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => setActiveContract(c)}
                className={`w-full text-left rounded-xl border p-4 transition-colors ${
                  activeContract?.id === c.id
                    ? "border-cyan-500 bg-cyan-50/60 dark:bg-cyan-500/10"
                    : "border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] hover:border-zinc-300 dark:hover:border-zinc-700"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-sm truncate text-zinc-900 dark:text-zinc-100">{c.name}</span>
                  <span
                    className={`text-[10px] uppercase px-2 py-0.5 rounded-full font-semibold shrink-0 ${
                      c.is_breaking
                        ? "bg-rose-500/10 text-rose-700 dark:text-rose-300 border border-rose-500/20"
                        : "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/20"
                    }`}
                  >
                    {c.status}
                  </span>
                </div>
                <div className="text-xs text-zinc-500 dark:text-zinc-400 mt-1 tabular-nums">
                  {(c.breaking_changes ?? []).length} breaking · {(c.compatibility_warnings ?? []).length} warnings
                </div>
              </button>
            ))}
          </div>

          {activeContract && (
            <div className="lg:col-span-9 space-y-5">
              <div className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                  <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-100">{activeContract.name}</h2>
                  <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5 font-mono">
                    {activeContract.base_version ? `v${activeContract.base_version} → ` : ""}v
                    {activeContract.target_version ?? "1.0.0"} · {activeContract.evidence_method}
                  </p>
                </div>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleRunTests(activeContract.id)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-cyan-600 dark:hover:bg-cyan-500 text-white px-4 py-2 text-xs font-medium self-start transition-colors"
                >
                  <Play className="h-3.5 w-3.5" /> Run Isolated Contract Checks
                </button>
              </div>

              {(activeContract.breaking_changes ?? []).length > 0 && (
                <section className="rounded-xl border border-rose-300 dark:border-rose-500/40 bg-rose-50/70 dark:bg-rose-500/10 p-5 space-y-3">
                  <h3 className="text-sm font-semibold text-rose-800 dark:text-rose-300 flex items-center gap-2 tabular-nums">
                    <AlertOctagon className="h-4 w-4" />
                    Detected Breaking Changes ({activeContract.breaking_changes?.length})
                  </h3>
                  <div className="space-y-2">
                    {activeContract.breaking_changes?.map((item, idx) => (
                      <div key={idx} className="rounded-lg bg-white/90 dark:bg-zinc-950/80 border border-rose-200 dark:border-rose-500/20 p-3 text-xs space-y-1">
                        <div className="font-semibold font-mono text-rose-700 dark:text-rose-300">
                          {item.change_type} — {item.http_method} {item.path}
                        </div>
                        <div className="text-zinc-700 dark:text-zinc-300">{item.message}</div>
                      </div>
                    ))}
                  </div>
                </section>
              )}

              {(activeContract.compatibility_warnings ?? []).length > 0 && (
                <section className="rounded-xl border border-amber-300 dark:border-amber-500/40 bg-amber-50/70 dark:bg-amber-500/10 p-5 space-y-3">
                  <h3 className="text-sm font-semibold text-amber-800 dark:text-amber-300 flex items-center gap-2 tabular-nums">
                    <AlertTriangle className="h-4 w-4" />
                    Possible Compatibility Concerns ({activeContract.compatibility_warnings?.length})
                  </h3>
                  <div className="space-y-2">
                    {activeContract.compatibility_warnings?.map((item, idx) => (
                      <div key={idx} className="rounded-lg bg-white/90 dark:bg-zinc-950/80 border border-amber-200 dark:border-amber-500/20 p-3 text-xs text-zinc-700 dark:text-zinc-300">
                        <span className="font-semibold font-mono">{item.change_type}:</span> {item.message}
                      </div>
                    ))}
                  </div>
                </section>
              )}

              {activeContract.execution_results && (
                <section className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5 space-y-3">
                  <h3 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">Isolated Contract Execution Results</h3>
                  <div className="space-y-2">
                    {activeContract.execution_results.map((res, idx) => (
                      <div
                        key={idx}
                        className="flex items-center justify-between gap-3 rounded-lg bg-zinc-50 dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 p-3 text-xs"
                      >
                        <div>
                          <div className="font-medium flex items-center gap-1.5 text-zinc-900 dark:text-zinc-100">
                            <CheckCircle2
                              className={`h-4 w-4 ${res.status === "passed" ? "text-emerald-500" : "text-rose-500"}`}
                            />
                            {res.test_name}
                          </div>
                          <div className="text-zinc-500 dark:text-zinc-400 mt-0.5">{res.message}</div>
                        </div>
                        <span className="px-2 py-0.5 rounded bg-zinc-200/80 dark:bg-zinc-800 font-mono text-zinc-700 dark:text-zinc-300 shrink-0">
                          {res.status} · {res.evidence_method}
                        </span>
                      </div>
                    ))}
                  </div>
                </section>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
