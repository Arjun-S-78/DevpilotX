import { useCallback, useEffect, useState } from "react";
import { Code2, FileCode2, Globe, Search, ShieldCheck } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { apiClient } from "../services/api";
import type {
  CodeSymbol,
  CodeSymbolDetail,
  Endpoint,
  Project,
  SourceFile,
  SourceFileDetail,
} from "../types/api";

type ExplorerTab = "symbols" | "endpoints" | "files";

const SYMBOL_TYPES = [
  { value: "", label: "All Types" },
  { value: "function", label: "Functions" },
  { value: "async_function", label: "Async Functions" },
  { value: "method", label: "Methods" },
  { value: "class", label: "Classes" },
  { value: "http_call", label: "HTTP Calls" },
  { value: "db_usage", label: "SQLAlchemy DB" },
  { value: "import", label: "Imports" },
];

export function RepositoryExplorerPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string>(searchParams.get("projectId") ?? "");
  const [selectedRepoId, setSelectedRepoId] = useState<string>(searchParams.get("repoId") ?? "");
  const [tab, setTab] = useState<ExplorerTab>("symbols");

  const [query, setQuery] = useState("");
  const [symbolType, setSymbolType] = useState("");

  const [symbols, setSymbols] = useState<CodeSymbol[]>([]);
  const [endpoints, setEndpoints] = useState<Endpoint[]>([]);
  const [files, setFiles] = useState<SourceFile[]>([]);

  const [selectedSymbol, setSelectedSymbol] = useState<CodeSymbolDetail | null>(null);
  const [selectedFile, setSelectedFile] = useState<SourceFileDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .get<Project[]>("/projects")
      .then((res) => {
        setProjects(res.data);
        if (res.data.length > 0) {
          setSelectedProjectId((prevProj) => {
            const chosenProjId = prevProj || res.data[0].id;
            const proj = res.data.find((p) => p.id === chosenProjId) ?? res.data[0];
            setSelectedRepoId((prevRepo) => prevRepo || (proj.repositories[0]?.id ?? ""));
            return chosenProjId;
          });
        }
      })
      .catch(() => setError("Failed to load projects."))
      .finally(() => setLoading(false));
  }, []);

  const activeProject = projects.find((p) => p.id === selectedProjectId);
  const repositories = activeProject?.repositories ?? [];

  const loadExplorerData = useCallback(async () => {
    if (!selectedRepoId) {
      setSymbols([]);
      setEndpoints([]);
      setFiles([]);
      return;
    }
    setError(null);
    try {
      const [symRes, epRes, fileRes] = await Promise.all([
        apiClient.get<CodeSymbol[]>("/symbols", {
          params: {
            project_id: selectedProjectId || undefined,
            repository_id: selectedRepoId,
            symbol_type: symbolType || undefined,
            q: query.trim() || undefined,
            limit: 150,
          },
        }),
        apiClient.get<Endpoint[]>(`/repositories/${selectedRepoId}/endpoints`),
        apiClient.get<SourceFile[]>(`/repositories/${selectedRepoId}/files`, {
          params: { q: query.trim() || undefined },
        }),
      ]);
      setSymbols(symRes.data);
      setEndpoints(epRes.data);
      setFiles(fileRes.data);
    } catch {
      setError("Failed to query repository intelligence data.");
    }
  }, [selectedProjectId, selectedRepoId, symbolType, query]);

  useEffect(() => {
    void loadExplorerData();
  }, [loadExplorerData]);

  const handleProjectChange = (projId: string) => {
    setSelectedProjectId(projId);
    const proj = projects.find((p) => p.id === projId);
    const firstRepo = proj?.repositories[0]?.id ?? "";
    setSelectedRepoId(firstRepo);
    setSelectedSymbol(null);
    setSelectedFile(null);
    setSearchParams(projId ? { projectId: projId, ...(firstRepo ? { repoId: firstRepo } : {}) } : {});
  };

  const handleRepoChange = (repoId: string) => {
    setSelectedRepoId(repoId);
    setSelectedSymbol(null);
    setSelectedFile(null);
    setSearchParams({
      ...(selectedProjectId ? { projectId: selectedProjectId } : {}),
      ...(repoId ? { repoId } : {}),
    });
  };

  const inspectSymbol = async (symbolId: string) => {
    setSelectedFile(null);
    try {
      const res = await apiClient.get<CodeSymbolDetail>(`/symbols/${symbolId}`);
      setSelectedSymbol(res.data);
    } catch {
      setError("Failed to load symbol evidence snippet.");
    }
  };

  const inspectFile = async (fileId: string) => {
    if (!selectedRepoId) return;
    setSelectedSymbol(null);
    try {
      const res = await apiClient.get<SourceFileDetail>(`/repositories/${selectedRepoId}/files/${fileId}`);
      setSelectedFile(res.data);
    } catch {
      setError("Failed to load source file content.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">Repository Explorer</h1>
        <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
          Inspect deterministic AST symbols, FastAPI endpoints, HTTP client calls, and SQLAlchemy usage with line-level
          source evidence.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-300 dark:border-rose-500/40 bg-rose-50 dark:bg-rose-500/10 p-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      <div className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-4 grid grid-cols-1 md:grid-cols-4 gap-3">
        <select
          aria-label="Select Project"
          value={selectedProjectId}
          onChange={(e) => handleProjectChange(e.target.value)}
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
          aria-label="Select Repository"
          value={selectedRepoId}
          onChange={(e) => handleRepoChange(e.target.value)}
          className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
        >
          <option value="">Select repository...</option>
          {repositories.map((r) => (
            <option key={r.id} value={r.id}>
              {r.name}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter Symbol Type"
          value={symbolType}
          onChange={(e) => setSymbolType(e.target.value)}
          className="rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
        >
          {SYMBOL_TYPES.map((t) => (
            <option key={t.value} value={t.value}>
              {t.label}
            </option>
          ))}
        </select>

        <div className="relative">
          <Search className="h-4 w-4 text-zinc-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search symbols or paths..."
            className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 pl-9 pr-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          />
        </div>
      </div>

      {!loading && !selectedRepoId ? (
        <div className="rounded-xl border border-dashed border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#111114] p-12 text-center">
          <Code2 className="h-10 w-10 text-zinc-400 mx-auto mb-3" />
          <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">No repository selected</h2>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Connect a repository inside a project and run ingestion to explore extracted symbols and endpoints.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-6 rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] overflow-hidden flex flex-col">
            <div className="flex border-b border-zinc-200 dark:border-zinc-800 text-sm font-medium">
              <button
                type="button"
                onClick={() => setTab("symbols")}
                className={`px-4 py-3 border-b-2 transition-colors tabular-nums ${
                  tab === "symbols"
                    ? "border-cyan-500 text-cyan-600 dark:text-cyan-400"
                    : "border-transparent text-zinc-500 hover:text-zinc-700 dark:hover:text-zinc-300"
                }`}
              >
                Symbols ({symbols.length})
              </button>
              <button
                type="button"
                onClick={() => setTab("endpoints")}
                className={`px-4 py-3 border-b-2 transition-colors tabular-nums ${
                  tab === "endpoints"
                    ? "border-cyan-500 text-cyan-600 dark:text-cyan-400"
                    : "border-transparent text-zinc-500 hover:text-zinc-700 dark:hover:text-zinc-300"
                }`}
              >
                Endpoints ({endpoints.length})
              </button>
              <button
                type="button"
                onClick={() => setTab("files")}
                className={`px-4 py-3 border-b-2 transition-colors tabular-nums ${
                  tab === "files"
                    ? "border-cyan-500 text-cyan-600 dark:text-cyan-400"
                    : "border-transparent text-zinc-500 hover:text-zinc-700 dark:hover:text-zinc-300"
                }`}
              >
                Files ({files.length})
              </button>
            </div>

            <div className="divide-y divide-zinc-100 dark:divide-zinc-800 max-h-[560px] overflow-y-auto">
              {tab === "symbols" &&
                (symbols.length === 0 ? (
                  <div className="p-8 text-center text-sm text-zinc-500 dark:text-zinc-400">
                    No matching symbols found. Run ingestion on the repository if not analyzed yet.
                  </div>
                ) : (
                  symbols.map((sym) => (
                    <button
                      key={sym.id}
                      type="button"
                      onClick={() => inspectSymbol(sym.id)}
                      className={`w-full text-left p-3.5 hover:bg-zinc-50 dark:hover:bg-zinc-800/50 transition-colors ${
                        selectedSymbol?.id === sym.id ? "bg-cyan-50/60 dark:bg-cyan-500/10" : ""
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium text-sm font-mono truncate text-zinc-900 dark:text-zinc-100">{sym.name}</span>
                        <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 shrink-0">
                          {sym.symbol_type}
                        </span>
                      </div>
                      <div className="text-xs text-zinc-500 dark:text-zinc-400 font-mono mt-1">
                        {sym.file_path}:{sym.line_number}
                      </div>
                    </button>
                  ))
                ))}

              {tab === "endpoints" &&
                (endpoints.length === 0 ? (
                  <div className="p-8 text-center text-sm text-zinc-500 dark:text-zinc-400">No FastAPI endpoints detected yet.</div>
                ) : (
                  endpoints.map((ep) => (
                    <div
                      key={ep.id}
                      onClick={() => ep.symbol_id && inspectSymbol(ep.symbol_id)}
                      className="p-3.5 hover:bg-zinc-50 dark:hover:bg-zinc-800/50 cursor-pointer transition-colors"
                    >
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-semibold font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/20">
                          {ep.http_method}
                        </span>
                        <span className="font-mono text-sm font-medium text-zinc-900 dark:text-zinc-100">{ep.path}</span>
                      </div>
                      <div className="text-xs text-zinc-500 dark:text-zinc-400 font-mono mt-1 flex items-center gap-2">
                        <Globe className="h-3.5 w-3.5" />
                        <span>
                          {ep.handler_name} — {ep.file_path}:{ep.line_number}
                        </span>
                      </div>
                    </div>
                  ))
                ))}

              {tab === "files" &&
                (files.length === 0 ? (
                  <div className="p-8 text-center text-sm text-zinc-500 dark:text-zinc-400">No files indexed yet.</div>
                ) : (
                  files.map((file) => (
                    <button
                      key={file.id}
                      type="button"
                      onClick={() => inspectFile(file.id)}
                      className={`w-full text-left p-3.5 hover:bg-zinc-50 dark:hover:bg-zinc-800/50 transition-colors ${
                        selectedFile?.id === file.id ? "bg-cyan-50/60 dark:bg-cyan-500/10" : ""
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-sm truncate flex items-center gap-2 text-zinc-900 dark:text-zinc-100">
                          <FileCode2 className="h-4 w-4 text-cyan-500 shrink-0" />
                          {file.file_path}
                        </span>
                        <span className="text-xs text-zinc-500 dark:text-zinc-400 shrink-0 tabular-nums">
                          {file.language} · {file.line_count} lines
                        </span>
                      </div>
                    </button>
                  ))
                ))}
            </div>
          </div>

          <div className="lg:col-span-6 rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5">
            {selectedSymbol ? (
              <div className="space-y-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h2 className="text-base font-semibold font-mono text-zinc-900 dark:text-zinc-100">{selectedSymbol.name}</h2>
                    <p className="text-xs text-zinc-500 dark:text-zinc-400 font-mono mt-0.5">
                      {selectedSymbol.file_path}:{selectedSymbol.line_number}
                    </p>
                  </div>
                  <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 border border-cyan-500/20 tabular-nums">
                    <ShieldCheck className="h-3.5 w-3.5" />
                    {selectedSymbol.analysis_method} ({Math.round(selectedSymbol.confidence * 100)}%)
                  </span>
                </div>

                {selectedSymbol.signature && (
                  <div className="rounded-lg bg-zinc-100 dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 p-2.5 font-mono text-xs overflow-x-auto text-zinc-800 dark:text-zinc-200">
                    {selectedSymbol.signature}
                  </div>
                )}

                {selectedSymbol.docstring && (
                  <p className="text-xs text-zinc-600 dark:text-zinc-300">{selectedSymbol.docstring}</p>
                )}

                <div className="rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-950 overflow-x-auto">
                  {selectedSymbol.snippet.map((line) => (
                    <div
                      key={line.line_number}
                      className={`flex font-mono text-xs px-3 py-0.5 ${
                        line.is_target ? "bg-cyan-500/15 text-cyan-950 dark:text-cyan-200 font-semibold" : "text-zinc-700 dark:text-zinc-300"
                      }`}
                    >
                      <span className="w-10 shrink-0 text-zinc-400 select-none tabular-nums">{line.line_number}</span>
                      <pre className="whitespace-pre">{line.text}</pre>
                    </div>
                  ))}
                </div>
              </div>
            ) : selectedFile ? (
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold font-mono text-zinc-900 dark:text-zinc-100">{selectedFile.file_path}</h2>
                  <span className="text-xs text-zinc-500 dark:text-zinc-400 tabular-nums">
                    {selectedFile.file_type} · {selectedFile.line_count} lines
                  </span>
                </div>
                <div className="rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-950 max-h-[500px] overflow-auto p-3 font-mono text-xs text-zinc-800 dark:text-zinc-200">
                  <pre className="whitespace-pre">{selectedFile.content_text ?? "File content omitted."}</pre>
                </div>
              </div>
            ) : (
              <div className="h-full min-h-[300px] flex flex-col items-center justify-center text-center text-sm text-zinc-500 dark:text-zinc-400">
                <Code2 className="h-8 w-8 text-zinc-400 mb-2" />
                Select a symbol, endpoint, or file on the left to inspect its source evidence.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
