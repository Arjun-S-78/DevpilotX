import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { Background, Controls, MarkerType, ReactFlow, type Edge, type Node } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  CheckCircle2,
  Plus,
  RefreshCw,
  Route,
  ShieldAlert,
  Sparkles,
  Trash2,
  XCircle,
} from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { apiClient } from "../services/api";
import type { Criticality, Journey, JourneyStep, MappingStatus, Project } from "../types/api";

const SAMPLE_CHECKOUT_YAML = `journey:
  name: Customer Checkout
  criticality: critical
  steps:
    - name: User Authentication
      endpoint: /api/auth/login
      method: POST
    - name: Product Selection
      endpoint: /api/products/{product_id}
      method: GET
    - name: Inventory Verification
      endpoint: /api/inventory/check
      method: POST
    - name: Payment Processing
      endpoint: /api/payment/process
      method: POST
    - name: Order Creation
      endpoint: /api/orders/create
      method: POST
    - name: Notification
      endpoint: /api/notifications/send
      method: POST`;

const STATUS_STYLES: Record<MappingStatus, { bg: string; border: string; badge: string }> = {
  MAPPED: {
    bg: "#064e3b",
    border: "#10b981",
    badge: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300",
  },
  UNMAPPED: {
    bg: "#1e293b",
    border: "#64748b",
    badge: "bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300",
  },
  BROKEN: {
    bg: "#4c0519",
    border: "#f43f5e",
    badge: "bg-rose-100 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300",
  },
  UNVERIFIED: {
    bg: "#451a03",
    border: "#f59e0b",
    badge: "bg-amber-100 text-amber-800 dark:bg-amber-500/15 dark:text-amber-300",
  },
};

export function ImpactTwinPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState(searchParams.get("projectId") ?? "");

  const [journeys, setJourneys] = useState<Journey[]>([]);
  const [selectedJourneyId, setSelectedJourneyId] = useState<string>("");
  const [selectedStep, setSelectedStep] = useState<JourneyStep | null>(null);

  const [showBuilder, setShowBuilder] = useState(false);
  const [builderMode, setBuilderMode] = useState<"yaml" | "ui">("yaml");
  const [yamlText, setYamlText] = useState(SAMPLE_CHECKOUT_YAML);
  const [uiName, setUiName] = useState("");
  const [uiCriticality, setUiCriticality] = useState<Criticality>("high");
  const [uiSteps, setUiSteps] = useState<Array<{ name: string; endpoint: string; http_method: string }>>([
    { name: "Payment", endpoint: "/api/payment/process", http_method: "POST" },
  ]);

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

  const loadJourneys = useCallback(async () => {
    if (!selectedProjectId) {
      setJourneys([]);
      return;
    }
    try {
      const res = await apiClient.get<Journey[]>("/journeys", { params: { project_id: selectedProjectId } });
      setJourneys(res.data);
      if (res.data.length > 0 && !res.data.some((j) => j.id === selectedJourneyId)) {
        setSelectedJourneyId(res.data[0].id);
        setSelectedStep(res.data[0].steps[0] ?? null);
      }
    } catch {
      setError("Failed to load ImpactTwin journeys.");
    }
  }, [selectedProjectId, selectedJourneyId]);

  useEffect(() => {
    void loadJourneys();
  }, [loadJourneys]);

  const activeJourney = journeys.find((j) => j.id === selectedJourneyId) ?? null;

  const handleCreateJourney = async (event: FormEvent) => {
    event.preventDefault();
    if (!selectedProjectId) return;
    setError(null);
    setBusy(true);
    try {
      const payload =
        builderMode === "yaml"
          ? { project_id: selectedProjectId, yaml_content: yamlText }
          : {
              project_id: selectedProjectId,
              name: uiName,
              criticality: uiCriticality,
              steps: uiSteps.map((s) => ({
                name: s.name,
                endpoint: s.endpoint,
                http_method: s.http_method || null,
              })),
            };
      const res = await apiClient.post<Journey>("/journeys", payload);
      setShowBuilder(false);
      setSelectedJourneyId(res.data.id);
      setSelectedStep(res.data.steps[0] ?? null);
      await loadJourneys();
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        "Failed to create business journey.";
      setError(detail);
    } finally {
      setBusy(false);
    }
  };

  const handleSuggestJourney = async () => {
    if (!selectedProjectId) return;
    setError(null);
    setBusy(true);
    try {
      const res = await apiClient.post<Journey>("/journeys/suggest", { project_id: selectedProjectId });
      setSelectedJourneyId(res.data.id);
      setSelectedStep(res.data.steps[0] ?? null);
      await loadJourneys();
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        "Could not generate AI suggestion.";
      setError(detail);
    } finally {
      setBusy(false);
    }
  };

  const handleValidate = async (journeyId: string) => {
    setBusy(true);
    setError(null);
    try {
      const res = await apiClient.post<{ journey: Journey }>(`/journeys/${journeyId}/validate`);
      await loadJourneys();
      setSelectedStep(res.data.journey.steps[0] ?? null);
    } catch {
      setError("Failed to validate journey.");
    } finally {
      setBusy(false);
    }
  };

  const handleApproval = async (journeyId: string, decision: "approve" | "reject") => {
    setBusy(true);
    setError(null);
    try {
      const res = await apiClient.post<Journey>(`/journeys/${journeyId}/approve`, { decision });
      await loadJourneys();
      setSelectedStep(res.data.steps[0] ?? null);
    } catch {
      setError("Failed to record approval decision.");
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (journeyId: string) => {
    try {
      await apiClient.delete(`/journeys/${journeyId}`);
      setSelectedJourneyId("");
      setSelectedStep(null);
      await loadJourneys();
    } catch {
      setError("Failed to delete journey.");
    }
  };

  const { flowNodes, flowEdges } = useMemo(() => {
    if (!activeJourney) return { flowNodes: [] as Node[], flowEdges: [] as Edge[] };
    const nodes: Node[] = [];
    const edges: Edge[] = [];

    activeJourney.steps.forEach((step, idx) => {
      const style = STATUS_STYLES[step.mapping_status] ?? STATUS_STYLES.UNVERIFIED;
      const x = 40 + idx * 270;
      const stepNodeId = `step:${step.id}`;

      nodes.push({
        id: stepNodeId,
        position: { x, y: 40 },
        data: {
          label: (
            <div className="text-left">
              <div className="text-[10px] uppercase tracking-wider opacity-80">
                Step {step.step_order} · {step.mapping_status}
              </div>
              <div className="text-xs font-semibold truncate max-w-[190px]">{step.name}</div>
              <div className="text-[11px] font-mono opacity-80 truncate max-w-[190px]">
                {step.expected_endpoint}
              </div>
            </div>
          ),
        },
        style: {
          background: style.bg,
          color: "#f8fafc",
          border: `2px solid ${style.border}`,
          borderRadius: "10px",
          padding: "8px 12px",
          width: 215,
        },
      });

      if (idx > 0) {
        const prevStepId = `step:${activeJourney.steps[idx - 1].id}`;
        edges.push({
          id: `flow:${prevStepId}->${stepNodeId}`,
          source: prevStepId,
          target: stepNodeId,
          style: { stroke: "#06b6d4", strokeWidth: 2 },
          markerEnd: { type: MarkerType.ArrowClosed, color: "#06b6d4" },
        });
      }

      if (step.file_path) {
        const codeNodeId = `code:${step.id}`;
        nodes.push({
          id: codeNodeId,
          position: { x, y: 190 },
          data: {
            label: (
              <div className="text-left">
                <div className="text-[10px] uppercase tracking-wider text-cyan-400">
                  {step.service_key ?? "service"} · {step.evidence_method}
                </div>
                <div className="text-xs font-mono truncate max-w-[190px]">
                  {step.evidence_details?.handler_name ?? step.file_path}
                </div>
                <div className="text-[11px] font-mono text-zinc-400 truncate max-w-[190px]">
                  {step.file_path}:{step.line_number ?? 1}
                </div>
              </div>
            ),
          },
          style: {
            background: "#111114",
            color: "#f4f4f5",
            border: "1.5px solid #06b6d4",
            borderRadius: "10px",
            padding: "8px 12px",
            width: 215,
          },
        });
        edges.push({
          id: `map:${stepNodeId}->${codeNodeId}`,
          source: stepNodeId,
          target: codeNodeId,
          label: "MAPS_TO",
          style: { stroke: style.border, strokeWidth: 1.5 },
          labelStyle: { fill: "#94a3b8", fontSize: 10 },
          markerEnd: { type: MarkerType.ArrowClosed, color: style.border },
        });

        const deps = step.evidence_details?.downstream_dependencies ?? [];
        deps.slice(0, 2).forEach((dep, depIdx) => {
          const depNodeId = `dep:${step.id}:${depIdx}`;
          nodes.push({
            id: depNodeId,
            position: { x, y: 330 + depIdx * 90 },
            data: {
              label: (
                <div className="text-left">
                  <div className="text-[10px] uppercase tracking-wider opacity-80">
                    {dep.unresolved ? "BROKEN DEPENDENCY" : dep.relationship}
                  </div>
                  <div className="text-xs font-mono truncate max-w-[190px]">{dep.target}</div>
                </div>
              ),
            },
            style: {
              background: dep.unresolved ? "#4c0519" : "#18181b",
              color: "#f8fafc",
              border: `1.5px solid ${dep.unresolved ? "#f43f5e" : "#71717a"}`,
              borderRadius: "8px",
              padding: "6px 10px",
              width: 215,
            },
          });
          edges.push({
            id: `dep:${codeNodeId}->${depNodeId}`,
            source: codeNodeId,
            target: depNodeId,
            animated: dep.unresolved,
            style: { stroke: dep.unresolved ? "#f43f5e" : "#71717a", strokeWidth: 1.5 },
            markerEnd: { type: MarkerType.ArrowClosed, color: dep.unresolved ? "#f43f5e" : "#71717a" },
          });
        });
      }
    });

    return { flowNodes: nodes, flowEdges: edges };
  }, [activeJourney]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">ImpactTwin — Business Journey Digital Twin</h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Connect critical user journeys to verified endpoints, functions, and downstream service dependencies.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Project"
            value={selectedProjectId}
            onChange={(e) => {
              setSelectedProjectId(e.target.value);
              setSelectedJourneyId("");
              setSelectedStep(null);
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

          <button
            type="button"
            disabled={!selectedProjectId || busy}
            onClick={handleSuggestJourney}
            className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/40 dark:border-cyan-500/40 text-cyan-700 dark:text-cyan-300 px-3 py-2 text-sm font-medium hover:bg-cyan-50 dark:hover:bg-cyan-500/10 transition-colors"
          >
            <Sparkles className="h-4 w-4" /> AI Suggest Journey
          </button>

          <button
            type="button"
            disabled={!selectedProjectId}
            onClick={() => setShowBuilder((prev) => !prev)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-cyan-600 dark:hover:bg-cyan-500 text-white px-4 py-2 text-sm font-medium transition-colors"
          >
            <Plus className="h-4 w-4" /> Define Journey
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-300 dark:border-rose-500/40 bg-rose-50 dark:bg-rose-500/10 p-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      {showBuilder && (
        <form
          onSubmit={handleCreateJourney}
          className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-6 space-y-4"
        >
          <div className="flex items-center justify-between">
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setBuilderMode("yaml")}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                  builderMode === "yaml"
                    ? "bg-zinc-900 text-white dark:bg-cyan-600"
                    : "bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300"
                }`}
              >
                YAML Definition
              </button>
              <button
                type="button"
                onClick={() => setBuilderMode("ui")}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                  builderMode === "ui"
                    ? "bg-zinc-900 text-white dark:bg-cyan-600"
                    : "bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300"
                }`}
              >
                Visual Builder
              </button>
            </div>
            {builderMode === "yaml" && (
              <button
                type="button"
                onClick={() => setYamlText(SAMPLE_CHECKOUT_YAML)}
                className="text-xs text-cyan-600 dark:text-cyan-400 hover:underline font-medium"
              >
                Load Customer Checkout Template
              </button>
            )}
          </div>

          {builderMode === "yaml" ? (
            <textarea
              rows={10}
              value={yamlText}
              onChange={(e) => setYamlText(e.target.value)}
              className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-950 p-3 font-mono text-xs text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
            />
          ) : (
            <div className="space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <input
                  type="text"
                  required
                  value={uiName}
                  onChange={(e) => setUiName(e.target.value)}
                  placeholder="Journey Name (e.g. Customer Checkout)"
                  className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
                />
                <select
                  value={uiCriticality}
                  onChange={(e) => setUiCriticality(e.target.value as Criticality)}
                  className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
                >
                  <option value="low">Low Criticality</option>
                  <option value="medium">Medium Criticality</option>
                  <option value="high">High Criticality</option>
                  <option value="critical">Critical</option>
                </select>
              </div>
              {uiSteps.map((step, idx) => (
                <div key={idx} className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                  <input
                    type="text"
                    required
                    value={step.name}
                    onChange={(e) => {
                      const next = [...uiSteps];
                      next[idx].name = e.target.value;
                      setUiSteps(next);
                    }}
                    placeholder="Step Name"
                    className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-1.5 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
                  />
                  <input
                    type="text"
                    required
                    value={step.endpoint}
                    onChange={(e) => {
                      const next = [...uiSteps];
                      next[idx].endpoint = e.target.value;
                      setUiSteps(next);
                    }}
                    placeholder="/api/payment/process"
                    className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-1.5 text-sm font-mono text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
                  />
                  <input
                    type="text"
                    value={step.http_method}
                    onChange={(e) => {
                      const next = [...uiSteps];
                      next[idx].http_method = e.target.value;
                      setUiSteps(next);
                    }}
                    placeholder="POST (optional)"
                    className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-1.5 text-sm font-mono text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
                  />
                </div>
              ))}
              <button
                type="button"
                onClick={() => setUiSteps((prev) => [...prev, { name: "", endpoint: "", http_method: "" }])}
                className="text-xs text-cyan-600 dark:text-cyan-400 hover:underline font-medium"
              >
                + Add Step
              </button>
            </div>
          )}

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowBuilder(false)}
              className="rounded-lg border border-zinc-300 dark:border-zinc-700 px-4 py-2 text-sm text-zinc-700 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={busy}
              className="rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-cyan-600 dark:hover:bg-cyan-500 text-white px-4 py-2 text-sm font-medium transition-colors"
            >
              {busy ? "Mapping..." : "Save & Map Journey"}
            </button>
          </div>
        </form>
      )}

      {journeys.length === 0 ? (
        <div className="rounded-xl border border-dashed border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#111114] p-12 text-center">
          <Route className="h-10 w-10 text-zinc-400 mx-auto mb-3" />
          <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">No ImpactTwin journeys defined yet</h2>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1 max-w-md mx-auto">
            Define a critical workflow like Customer Checkout using YAML or UI, or generate an AI-assisted draft to
            verify against your codebase.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-3 space-y-2">
            {journeys.map((journey) => (
              <button
                key={journey.id}
                type="button"
                onClick={() => {
                  setSelectedJourneyId(journey.id);
                  setSelectedStep(journey.steps[0] ?? null);
                }}
                className={`w-full text-left rounded-xl border p-4 transition-colors ${
                  activeJourney?.id === journey.id
                    ? "border-cyan-500 bg-cyan-50/60 dark:bg-cyan-500/10"
                    : "border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] hover:border-zinc-300 dark:hover:border-zinc-700"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-sm truncate text-zinc-900 dark:text-zinc-100">{journey.name}</span>
                  <span className="text-[10px] uppercase font-mono px-1.5 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 shrink-0">
                    {journey.status}
                  </span>
                </div>
                <div className="text-xs text-zinc-500 dark:text-zinc-400 mt-1.5 flex items-center justify-between tabular-nums">
                  <span>{journey.steps.length} steps</span>
                  <span className="capitalize">{journey.criticality}</span>
                </div>
                {journey.is_ai_suggested && (
                  <div className="mt-2 text-[11px] font-medium text-amber-600 dark:text-amber-400 font-mono">
                    AI_SUGGESTED · {journey.approval_status}
                  </div>
                )}
              </button>
            ))}
          </div>

          {activeJourney && (
            <div className="lg:col-span-9 space-y-5">
              <div className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-100">{activeJourney.name}</h2>
                    <span className="text-xs uppercase font-mono px-2 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300">
                      {activeJourney.status}
                    </span>
                    <span className="text-xs font-mono px-2 py-0.5 rounded bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 border border-cyan-500/20">
                      {activeJourney.evidence_method}
                    </span>
                  </div>
                  {activeJourney.description && (
                    <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">{activeJourney.description}</p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {activeJourney.approval_status === "pending_approval" && (
                    <>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleApproval(activeJourney.id, "approve")}
                        className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white px-3 py-1.5 text-xs font-medium transition-colors"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" /> Approve
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleApproval(activeJourney.id, "reject")}
                        className="inline-flex items-center gap-1 rounded-lg border border-rose-300 dark:border-rose-500/40 text-rose-600 dark:text-rose-400 px-3 py-1.5 text-xs font-medium hover:bg-rose-50 dark:hover:bg-rose-500/10 transition-colors"
                      >
                        <XCircle className="h-3.5 w-3.5" /> Reject
                      </button>
                    </>
                  )}
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleValidate(activeJourney.id)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-cyan-600 dark:hover:bg-cyan-500 text-white px-3 py-1.5 text-xs font-medium transition-colors"
                  >
                    <RefreshCw className="h-3.5 w-3.5" /> Validate Mapping
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(activeJourney.id)}
                    className="p-1.5 rounded-lg border border-zinc-300 dark:border-zinc-700 text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-500/10 transition-colors"
                    title="Delete Journey"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>

              <div className="h-[420px] rounded-xl border border-zinc-200 dark:border-zinc-800 bg-[#09090b] overflow-hidden">
                <ReactFlow
                  nodes={flowNodes}
                  edges={flowEdges}
                  fitView
                  onNodeClick={(_evt, node) => {
                    const stepId = node.id.split(":")[1];
                    const match = activeJourney.steps.find((s) => s.id === stepId) ?? null;
                    if (match) setSelectedStep(match);
                  }}
                >
                  <Background color="#27272a" gap={18} />
                  <Controls />
                </ReactFlow>
              </div>

              {selectedStep && (
                <div className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5 space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <span className="text-xs text-zinc-500 dark:text-zinc-400 tabular-nums">Step {selectedStep.step_order}</span>
                      <h3 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">{selectedStep.name}</h3>
                    </div>
                    <span
                      className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                        STATUS_STYLES[selectedStep.mapping_status].badge
                      }`}
                    >
                      {selectedStep.mapping_status}
                    </span>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                    <div className="rounded-lg bg-zinc-50 dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 p-3">
                      <div className="text-zinc-500 dark:text-zinc-400">Expected Endpoint</div>
                      <div className="font-mono font-medium mt-0.5 text-zinc-900 dark:text-zinc-100">{selectedStep.expected_endpoint}</div>
                    </div>
                    <div className="rounded-lg bg-zinc-50 dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 p-3">
                      <div className="text-zinc-500 dark:text-zinc-400">Code Evidence</div>
                      <div className="font-mono font-medium mt-0.5 text-zinc-900 dark:text-zinc-100">
                        {selectedStep.file_path
                          ? `${selectedStep.file_path}:${selectedStep.line_number ?? 1}`
                          : "No code evidence"}
                      </div>
                    </div>
                    <div className="rounded-lg bg-zinc-50 dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 p-3">
                      <div className="text-zinc-500 dark:text-zinc-400">Trust & Confidence</div>
                      <div className="font-medium mt-0.5 text-zinc-900 dark:text-zinc-100 tabular-nums">
                        {selectedStep.evidence_method} ({Math.round(selectedStep.confidence * 100)}%)
                      </div>
                    </div>
                  </div>

                  {selectedStep.evidence_details?.reason && (
                    <div className="flex items-start gap-2 text-xs text-zinc-600 dark:text-zinc-300 pt-1">
                      <ShieldAlert className="h-4 w-4 text-cyan-500 shrink-0 mt-0.5" />
                      <span>{selectedStep.evidence_details.reason}</span>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
