import { useCallback, useEffect, useState } from "react";
import { Download, FileText } from "lucide-react";
import { apiClient } from "../services/api";
import type { AnalysisReport, ReportListItem } from "../types/api";

export function ReportsPage() {
  const [items, setItems] = useState<ReportListItem[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [report, setReport] = useState<AnalysisReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadReportDetail = useCallback(async (reportId: string) => {
    setSelectedId(reportId);
    try {
      const res = await apiClient.get<AnalysisReport>(`/reports/${reportId}`);
      setReport(res.data);
    } catch {
      setError("Failed to generate report details.");
    }
  }, []);

  useEffect(() => {
    apiClient
      .get<ReportListItem[]>("/reports")
      .then((res) => {
        setItems(res.data);
        if (res.data.length > 0) {
          void loadReportDetail(res.data[0].report_id);
        }
      })
      .catch(() => setError("Failed to load available reports."))
      .finally(() => setLoading(false));
  }, [loadReportDetail]);

  const handleDownload = async (format: "markdown" | "json") => {
    if (!selectedId) return;
    try {
      const response = await apiClient.get(`/reports/${selectedId}/download`, {
        params: { format },
        responseType: "blob",
      });
      const blob = new Blob([response.data]);
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `devpilot-report-${selectedId}.${format === "json" ? "json" : "md"}`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch {
      setError("Failed to download report.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">Analysis Reports</h1>
        <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
          Comprehensive, downloadable intelligence reports uniting architecture, journeys, risk scores, and evidence.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-300 dark:border-rose-500/40 bg-rose-50 dark:bg-rose-500/10 p-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="text-sm text-zinc-500 dark:text-zinc-400">Loading reports...</div>
      ) : items.length === 0 ? (
        <div className="rounded-xl border border-dashed border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#111114] p-12 text-center">
          <FileText className="h-10 w-10 text-zinc-400 mx-auto mb-3" />
          <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">No reports available yet</h2>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Create a project or run a Change Impact Analysis to generate downloadable engineering reports.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-4 space-y-2">
            {items.map((item) => (
              <button
                key={`${item.report_type}-${item.report_id}`}
                type="button"
                onClick={() => void loadReportDetail(item.report_id)}
                className={`w-full text-left rounded-xl border p-4 transition-colors ${
                  selectedId === item.report_id
                    ? "border-cyan-500 bg-cyan-50/60 dark:bg-cyan-500/10"
                    : "border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] hover:border-zinc-300 dark:hover:border-zinc-700"
                }`}
              >
                <div className="font-semibold text-sm truncate text-zinc-900 dark:text-zinc-100">{item.title}</div>
                <div className="text-xs text-zinc-500 dark:text-zinc-400 mt-1.5 flex items-center justify-between">
                  <span>{item.project_name}</span>
                  <span className="uppercase text-[10px] font-mono px-1.5 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-300">
                    {item.report_type}
                  </span>
                </div>
              </button>
            ))}
          </div>

          {report && (
            <div className="lg:col-span-8 space-y-5">
              <div className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                  <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-100">{report.project_overview.name}</h2>
                  <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5 tabular-nums">
                    Generated {new Date(report.generated_at).toLocaleString()} · {report.evidence.length} evidence items
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => void handleDownload("markdown")}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-cyan-600 dark:hover:bg-cyan-500 text-white px-3.5 py-2 text-xs font-medium transition-colors"
                  >
                    <Download className="h-3.5 w-3.5" /> Markdown (.md)
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleDownload("json")}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 dark:border-zinc-700 px-3.5 py-2 text-xs font-medium text-zinc-700 dark:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-colors"
                  >
                    <Download className="h-3.5 w-3.5" /> JSON
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-4">
                  <div className="text-zinc-500 dark:text-zinc-400">Services</div>
                  <div className="text-xl font-semibold mt-1 tabular-nums text-zinc-900 dark:text-zinc-100">{report.architecture_summary.total_services}</div>
                </div>
                <div className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-4">
                  <div className="text-zinc-500 dark:text-zinc-400">Endpoints</div>
                  <div className="text-xl font-semibold mt-1 tabular-nums text-zinc-900 dark:text-zinc-100">{report.architecture_summary.total_endpoints}</div>
                </div>
                <div className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-4">
                  <div className="text-zinc-500 dark:text-zinc-400">Risk Score</div>
                  <div className="text-xl font-semibold mt-1 tabular-nums text-zinc-900 dark:text-zinc-100">{report.risk_assessment.risk_score ?? "—"}</div>
                </div>
                <div className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-4">
                  <div className="text-zinc-500 dark:text-zinc-400">Journeys</div>
                  <div className="text-xl font-semibold mt-1 tabular-nums text-zinc-900 dark:text-zinc-100">{report.affected_business_journeys.length}</div>
                </div>
              </div>

              <div className="rounded-xl border border-zinc-200 dark:border-zinc-800/90 bg-white dark:bg-[#111114] p-5 space-y-4 text-xs">
                <div>
                  <h3 className="text-sm font-semibold mb-1 text-zinc-900 dark:text-zinc-100">Affected Services & APIs</h3>
                  <p className="text-zinc-500 dark:text-zinc-400">
                    Services: {report.affected_services.join(", ") || "None"} · APIs:{" "}
                    {report.affected_apis.map((a) => `${a.http_method} ${a.path}`).join(", ") || "None"}
                  </p>
                </div>
                <div>
                  <h3 className="text-sm font-semibold mb-1 text-zinc-900 dark:text-zinc-100">Recommended Tests</h3>
                  {report.recommended_tests.length === 0 ? (
                    <p className="text-zinc-500 dark:text-zinc-400">No tests flagged.</p>
                  ) : (
                    <ul className="space-y-1.5 list-disc list-inside text-zinc-600 dark:text-zinc-300">
                      {report.recommended_tests.map((t, idx) => (
                        <li key={idx}>
                          <span className="font-medium text-zinc-900 dark:text-zinc-100">{t.action}</span> — {t.reason}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
