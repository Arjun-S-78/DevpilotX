import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Background,
  Controls,
  MarkerType,
  MiniMap,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { Network, RefreshCw, Search, ShieldCheck } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { apiClient } from "../services/api";
import type {
  ArchitectureGraph,
  ArchitectureGraphEdge,
  ArchitectureGraphNode,
  Project,
} from "../types/api";

const NODE_COLORS: Record<string, { bg: string; border: string; text: string }> = {
  service: { bg: "#312e81", border: "#6366f1", text: "#eef2ff" },
  module: { bg: "#0f172a", border: "#38bdf8", text: "#e0f2fe" },
  endpoint: { bg: "#064e3b", border: "#10b981", text: "#d1fae5" },
  function: { bg: "#1e293b", border: "#94a3b8", text: "#f1f5f9" },
  database: { bg: "#451a03", border: "#f59e0b", text: "#fef3c7" },
};

const EDGE_COLORS: Record<string, string> = {
  CALLS_SERVICE: "#f43f5e",
  CALLS_HTTP: "#10b981",
  READS_WRITES_DB: "#f59e0b",
  EXPOSES: "#6366f1",
  IMPORTS: "#38bdf8",
  CONTAINS: "#64748b",
  HANDLED_BY: "#a855f7",
};

const ALL_NODE_TYPES = ["service", "module", "endpoint", "function", "database"];

export function ArchitectureMapPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState(searchParams.get("projectId") ?? "");

  const [graph, setGraph] = useState<ArchitectureGraph | null>(null);
  const [selectedNodeTypes, setSelectedNodeTypes] = useState<string[]>([
    "service",
    "endpoint",
    "database",
    "module",
  ]);
  const [selectedServiceKey, setSelectedServiceKey] = useState("");
  const [selectedRelType, setSelectedRelType] = useState("");
  const [search, setSearch] = useState("");

  const [selectedNode, setSelectedNode] = useState<ArchitectureGraphNode | null>(null);
  const [selectedEdge, setSelectedEdge] = useState<ArchitectureGraphEdge | null>(null);
  const [building, setBuilding] = useState(false);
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

  const loadGraph = useCallback(async () => {
    if (!selectedProjectId) {
      setGraph(null);
      return;
    }
    setError(null);
    try {
      const response = await apiClient.get<ArchitectureGraph>(`/graph/${selectedProjectId}`, {
        params: {
          node_types: selectedNodeTypes.length > 0 ? selectedNodeTypes.join(",") : undefined,
          service_key: selectedServiceKey || undefined,
          relationship_type: selectedRelType || undefined,
          search: search.trim() || undefined,
        },
      });
      setGraph(response.data);
    } catch {
      setError("Failed to load architecture dependency graph.");
    }
  }, [selectedProjectId, selectedNodeTypes, selectedServiceKey, selectedRelType, search]);

  useEffect(() => {
    void loadGraph();
  }, [loadGraph]);

  const handleRebuild = async () => {
    if (!selectedProjectId) return;
    setBuilding(true);
    setError(null);
    try {
      await apiClient.post(`/graph/${selectedProjectId}/build`);
      await loadGraph();
    } catch {
      setError("Failed to rebuild architecture graph.");
    } finally {
      setBuilding(false);
    }
  };

  const toggleNodeType = (type: string) => {
    setSelectedNodeTypes((prev) =>
      prev.includes(type) ? prev.filter((item) => item !== type) : [...prev, type]
    );
  };

  const flowNodes: Node[] = useMemo(() => {
    if (!graph) return [];
    return graph.nodes.map((node) => {
      const palette = NODE_COLORS[node.node_type] ?? NODE_COLORS.function;
      return {
        id: node.node_id,
        position: { x: node.position_x, y: node.position_y },
        data: {
          label: (
            <div className="text-left">
              <div className="text-[10px] uppercase tracking-wider opacity-75">{node.node_type}</div>
              <div className="text-xs font-medium truncate max-w-[190px]">{node.label}</div>
            </div>
          ),
        },
        style: {
          background: palette.bg,
          color: palette.text,
          border: `1.5px solid ${palette.border}`,
          borderRadius: "10px",
          padding: "8px 12px",
          minWidth: 180,
        },
      };
    });
  }, [graph]);

  const flowEdges: Edge[] = useMemo(() => {
    if (!graph) return [];
    return graph.edges.map((edge) => {
      const color = EDGE_COLORS[edge.relationship_type] ?? "#64748b";
      return {
        id: edge.edge_id,
        source: edge.source_id,
        target: edge.target_id,
        label: edge.relationship_type,
        animated: edge.relationship_type === "CALLS_SERVICE" || edge.relationship_type === "CALLS_HTTP",
        style: { stroke: color, strokeWidth: 1.8 },
        labelStyle: { fill: "#94a3b8", fontSize: 10 },
        markerEnd: { type: MarkerType.ArrowClosed, color },
      };
    });
  }, [graph]);

  const nodeConnections = useMemo(() => {
    if (!selectedNode || !graph) return { incoming: [], outgoing: [] };
    return {
      incoming: graph.edges.filter((e) => e.target_id === selectedNode.node_id),
      outgoing: graph.edges.filter((e) => e.source_id === selectedNode.node_id),
    };
  }, [selectedNode, graph]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">Architecture Map</h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Interactive NetworkX dependency graph connecting services, endpoints, modules, functions, and databases.
          </p>
        </div>
        <button
          type="button"
          disabled={!selectedProjectId || building}
          onClick={handleRebuild}
          className="inline-flex items-center gap-2 rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-cyan-600 dark:hover:bg-cyan-500 disabled:opacity-50 text-white px-4 py-2 text-sm font-medium self-start transition-colors"
        >
          <RefreshCw className={`h-4 w-4 ${building ? "animate-spin" : ""}`} />
          {building ? "Building Graph..." : "Rebuild Graph"}
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-300 dark:border-rose-500/40 bg-rose-50 dark:bg-rose-500/10 p-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      <div className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-4 space-y-3">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <select
            aria-label="Project"
            value={selectedProjectId}
            onChange={(e) => {
              setSelectedProjectId(e.target.value);
              setSelectedNode(null);
              setSelectedEdge(null);
              setSearchParams(e.target.value ? { projectId: e.target.value } : {});
            }}
            className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          >
            <option value="">Select project...</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter Service"
            value={selectedServiceKey}
            onChange={(e) => setSelectedServiceKey(e.target.value)}
            className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          >
            <option value="">All Services ({graph?.services.length ?? 0})</option>
            {(graph?.services ?? []).map((svc) => (
              <option key={svc.service_key} value={svc.service_key}>
                {svc.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter Relationship"
            value={selectedRelType}
            onChange={(e) => setSelectedRelType(e.target.value)}
            className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          >
            <option value="">All Relationships</option>
            <option value="CALLS_SERVICE">CALLS_SERVICE</option>
            <option value="CALLS_HTTP">CALLS_HTTP</option>
            <option value="EXPOSES">EXPOSES</option>
            <option value="READS_WRITES_DB">READS_WRITES_DB</option>
            <option value="IMPORTS">IMPORTS</option>
            <option value="CONTAINS">CONTAINS</option>
          </select>

          <div className="relative">
            <Search className="h-4 w-4 text-zinc-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter nodes..."
              className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 pl-9 pr-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-1">
          <span className="text-xs text-zinc-500 dark:text-zinc-400 mr-1">Layers:</span>
          {ALL_NODE_TYPES.map((type) => {
            const active = selectedNodeTypes.includes(type);
            return (
              <button
                key={type}
                type="button"
                onClick={() => toggleNodeType(type)}
                className={`px-2.5 py-1 rounded-full text-xs font-medium capitalize border transition-colors ${
                  active
                    ? "bg-zinc-900 text-white border-zinc-900 dark:bg-cyan-600 dark:border-cyan-500"
                    : "border-zinc-300 dark:border-zinc-700 text-zinc-500 dark:text-zinc-400 hover:text-zinc-800 dark:hover:text-zinc-200"
                }`}
              >
                {type}
              </button>
            );
          })}
          {graph && (
            <span className="ml-auto text-xs text-zinc-500 dark:text-zinc-400 tabular-nums">
              Showing {graph.nodes.length} nodes · {graph.edges.length} edges
            </span>
          )}
        </div>
      </div>

      {!graph || graph.nodes.length === 0 ? (
        <div className="rounded-xl border border-dashed border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#111114] p-12 text-center">
          <Network className="h-10 w-10 text-zinc-400 mx-auto mb-3" />
          <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">No architecture nodes discovered yet</h2>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1 max-w-md mx-auto">
            Ingest a repository in your project first, or widen the layer filters above to inspect discovered components.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div className="lg:col-span-8 h-[580px] rounded-xl border border-zinc-200 dark:border-zinc-800 bg-[#09090b] overflow-hidden">
            <ReactFlow
              nodes={flowNodes}
              edges={flowEdges}
              fitView
              onNodeClick={(_evt, node) => {
                setSelectedEdge(null);
                const match = graph.nodes.find((n) => n.node_id === node.id) ?? null;
                setSelectedNode(match);
              }}
              onEdgeClick={(_evt, edge) => {
                setSelectedNode(null);
                const match = graph.edges.find((e) => e.edge_id === edge.id) ?? null;
                setSelectedEdge(match);
              }}
            >
              <Background color="#27272a" gap={18} />
              <Controls />
              <MiniMap nodeStrokeWidth={2} zoomable pannable />
            </ReactFlow>
          </div>

          <div className="lg:col-span-4 rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5 overflow-y-auto max-h-[580px] space-y-4">
            <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">Dependency & Evidence Inspector</h2>

            {selectedEdge ? (
              <div className="space-y-3 text-sm">
                <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 border border-cyan-500/20 tabular-nums">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  {selectedEdge.evidence_type} ({Math.round(selectedEdge.confidence * 100)}%)
                </div>
                <div className="rounded-lg bg-zinc-50 dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 p-3 space-y-1">
                  <div className="text-xs text-zinc-500 dark:text-zinc-400">Relationship</div>
                  <div className="font-mono font-semibold text-zinc-900 dark:text-zinc-100">{selectedEdge.relationship_type}</div>
                  <div className="text-xs mt-2 text-zinc-700 dark:text-zinc-300">
                    <span className="font-medium">{selectedEdge.source_label}</span> →{" "}
                    <span className="font-medium">{selectedEdge.target_label}</span>
                  </div>
                </div>
                {selectedEdge.file_path && (
                  <div className="text-xs font-mono text-zinc-500 dark:text-zinc-400">
                    Evidence: {selectedEdge.file_path}
                    {selectedEdge.line_number ? `:${selectedEdge.line_number}` : ""}
                  </div>
                )}
              </div>
            ) : selectedNode ? (
              <div className="space-y-4 text-sm">
                <div>
                  <span className="text-xs uppercase tracking-wider text-cyan-600 dark:text-cyan-400 font-semibold">
                    {selectedNode.node_type}
                  </span>
                  <h3 className="text-base font-semibold break-all mt-0.5 text-zinc-900 dark:text-zinc-100">{selectedNode.label}</h3>
                  {selectedNode.file_path && (
                    <p className="text-xs font-mono text-zinc-500 dark:text-zinc-400 mt-1">
                      {selectedNode.file_path}
                      {selectedNode.line_number ? `:${selectedNode.line_number}` : ""}
                    </p>
                  )}
                </div>

                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400 mb-2 tabular-nums">
                    Outgoing Dependencies ({nodeConnections.outgoing.length})
                  </h4>
                  {nodeConnections.outgoing.length === 0 ? (
                    <p className="text-xs text-zinc-500 dark:text-zinc-400">None</p>
                  ) : (
                    <div className="space-y-2">
                      {nodeConnections.outgoing.map((edge) => (
                        <button
                          key={edge.edge_id}
                          type="button"
                          onClick={() => {
                            setSelectedNode(null);
                            setSelectedEdge(edge);
                          }}
                          className="w-full text-left rounded-lg border border-zinc-200 dark:border-zinc-800 p-2.5 text-xs hover:bg-zinc-50 dark:hover:bg-zinc-800/60 transition-colors"
                        >
                          <div className="font-mono font-semibold text-zinc-900 dark:text-zinc-100">{edge.relationship_type}</div>
                          <div className="truncate mt-0.5 text-zinc-700 dark:text-zinc-300">→ {edge.target_label}</div>
                          {edge.file_path && (
                            <div className="text-[11px] font-mono text-zinc-500 dark:text-zinc-400 mt-0.5 tabular-nums">
                              {edge.file_path}:{edge.line_number ?? 1} ({Math.round(edge.confidence * 100)}%)
                            </div>
                          )}
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400 mb-2 tabular-nums">
                    Incoming Consumers ({nodeConnections.incoming.length})
                  </h4>
                  {nodeConnections.incoming.length === 0 ? (
                    <p className="text-xs text-zinc-500 dark:text-zinc-400">None</p>
                  ) : (
                    <div className="space-y-2">
                      {nodeConnections.incoming.map((edge) => (
                        <button
                          key={edge.edge_id}
                          type="button"
                          onClick={() => {
                            setSelectedNode(null);
                            setSelectedEdge(edge);
                          }}
                          className="w-full text-left rounded-lg border border-zinc-200 dark:border-zinc-800 p-2.5 text-xs hover:bg-zinc-50 dark:hover:bg-zinc-800/60 transition-colors"
                        >
                          <div className="font-mono font-semibold text-zinc-900 dark:text-zinc-100">{edge.relationship_type}</div>
                          <div className="truncate mt-0.5 text-zinc-700 dark:text-zinc-300">← {edge.source_label}</div>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ) : (
              <div className="text-sm text-zinc-500 dark:text-zinc-400 space-y-3">
                <p>Click any node or dependency edge on the canvas to inspect its source evidence.</p>
                {graph.stats.unresolved_http_targets && graph.stats.unresolved_http_targets.length > 0 && (
                  <div className="rounded-lg border border-amber-300 dark:border-amber-500/40 bg-amber-50 dark:bg-amber-500/10 p-3 text-xs text-amber-800 dark:text-amber-300">
                    <div className="font-semibold mb-1 tabular-nums">
                      Unresolved External Targets ({graph.stats.unresolved_http_targets.length})
                    </div>
                    {graph.stats.unresolved_http_targets.slice(0, 4).map((item, idx) => (
                      <div key={idx} className="font-mono truncate">
                        {item.http_method} {item.target} ({item.file_path}:{item.line_number})
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
