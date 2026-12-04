export type Criticality = "low" | "medium" | "high" | "critical";
export type RepoProvider = "github" | "local" | "git";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  organization_id: string;
  organization_name: string | null;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Repository {
  id: string;
  project_id: string;
  name: string;
  provider: RepoProvider;
  repo_url: string | null;
  local_path: string | null;
  default_branch: string;
  access_mode: string;
  connection_status: "pending" | "connected" | "error";
  last_commit_sha: string | null;
  last_synced_at: string | null;
  status_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface AnalysisRunSummary {
  id: string;
  project_id: string;
  repository_id: string | null;
  run_type: string;
  status: string;
  commit_sha: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface Project {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  criticality: Criticality;
  default_branch: string;
  organization_id: string;
  owner_id: string;
  created_at: string;
  updated_at: string;
  repositories: Repository[];
  analysis_runs_count: number;
}

export interface ProjectDetail extends Project {
  analysis_runs: AnalysisRunSummary[];
}

export interface DashboardOverview {
  total_projects: number;
  repositories_connected: number;
  repositories_analyzed: number;
  architecture_components: number;
  active_analysis_runs: number;
  high_risk_changes: number;
  affected_business_journeys: number;
  risk_distribution?: Record<string, number>;
  journey_status_counts?: Record<string, number>;
  recent_analyses: AnalysisRunSummary[];
}

export interface SystemInfo {
  application: string;
  version: string;
  stage: string;
  description: string;
}

export interface RepositoryIngestResponse {
  analysis_run_id: string;
  repository_id: string;
  status: string;
  commit_sha: string | null;
  files_scanned: number;
  files_parsed: number;
  total_symbols: number;
  total_endpoints: number;
}

export interface SourceFile {
  id: string;
  project_id: string;
  repository_id: string;
  file_path: string;
  language: string;
  file_type: string;
  line_count: number;
  size_bytes: number;
  content_hash: string;
  parse_errors: string[] | null;
  updated_at: string;
}

export interface SourceFileDetail extends SourceFile {
  content_text: string | null;
}

export interface CodeSymbol {
  id: string;
  project_id: string;
  repository_id: string;
  source_file_id: string;
  name: string;
  qualified_name: string;
  symbol_type: string;
  file_path: string;
  line_number: number;
  end_line_number: number | null;
  signature: string | null;
  docstring: string | null;
  metadata_json: Record<string, unknown> | null;
  analysis_method: string;
  confidence: number;
  verification_status: string;
}

export interface CodeLine {
  line_number: number;
  text: string;
  is_target: boolean;
}

export interface CodeSymbolDetail extends CodeSymbol {
  snippet: CodeLine[];
}

export interface Endpoint {
  id: string;
  project_id: string;
  repository_id: string;
  source_file_id: string;
  symbol_id: string | null;
  http_method: string;
  path: string;
  handler_name: string;
  router_prefix: string;
  file_path: string;
  line_number: number;
  end_line_number: number | null;
  analysis_method: string;
  confidence: number;
}

export interface DiscoveredService {
  id: string;
  project_id: string;
  repository_id: string | null;
  service_key: string;
  name: string;
  service_type: string;
  root_path: string;
  entry_file: string | null;
  line_number: number;
  evidence_type: string;
  confidence: number;
}

export interface ArchitectureGraphNode {
  node_id: string;
  label: string;
  node_type: "service" | "module" | "endpoint" | "function" | "database" | string;
  service_key: string | null;
  file_path: string | null;
  line_number: number | null;
  metadata: Record<string, unknown>;
  position_x: number;
  position_y: number;
}

export interface ArchitectureGraphEdge {
  edge_id: string;
  source_id: string;
  target_id: string;
  source_label: string;
  target_label: string;
  source_type: string;
  target_type: string;
  relationship_type: string;
  evidence_type: string;
  confidence: number;
  file_path: string | null;
  line_number: number | null;
  metadata: Record<string, unknown>;
}

export interface ArchitectureGraph {
  project_id: string;
  services: DiscoveredService[];
  nodes: ArchitectureGraphNode[];
  edges: ArchitectureGraphEdge[];
  stats: {
    total_services?: number;
    total_nodes?: number;
    total_edges?: number;
    connected_components?: number;
    unresolved_http_targets?: Array<{
      target: string;
      http_method: string;
      file_path: string;
      line_number: number;
    }>;
  };
}

export type MappingStatus = "MAPPED" | "UNMAPPED" | "BROKEN" | "UNVERIFIED";

export interface JourneyStep {
  id: string;
  journey_id: string;
  project_id: string;
  step_order: number;
  name: string;
  expected_endpoint: string;
  expected_http_method: string | null;
  expected_service: string | null;
  mapping_status: MappingStatus;
  endpoint_id: string | null;
  symbol_id: string | null;
  service_key: string | null;
  file_path: string | null;
  line_number: number | null;
  evidence_method: string;
  confidence: number;
  evidence_details: {
    reason?: string;
    handler_name?: string;
    matched_path?: string;
    matched_method?: string;
    downstream_dependencies?: Array<{
      target: string;
      relationship: string;
      file_path: string | null;
      line_number: number | null;
      unresolved: boolean;
    }>;
    broken_dependencies?: Array<{
      target: string;
      reason: string;
    }>;
  } | null;
}

export interface Journey {
  id: string;
  project_id: string;
  name: string;
  description: string | null;
  criticality: Criticality;
  definition_source: "ui" | "yaml" | "ai_suggested";
  yaml_content: string | null;
  status: "mapped" | "unmapped" | "broken" | "unverified";
  is_ai_suggested: boolean;
  approval_status: "approved" | "pending_approval" | "rejected";
  approved_by_id: string | null;
  approved_at: string | null;
  evidence_method: string;
  last_validated_at: string | null;
  created_at: string;
  updated_at: string;
  steps: JourneyStep[];
}

export interface RiskFactor {
  name: string;
  weight: number;
  available: boolean;
  raw_score: number | null;
  normalized_weight: number;
  weighted_contribution: number;
  explanation: string;
}

export interface ImpactFinding {
  id: string;
  project_id: string;
  change_analysis_id: string;
  title: string;
  description: string;
  severity: "low" | "medium" | "high" | "critical";
  category: string;
  evidence_source: string;
  file_path: string | null;
  line_number: number | null;
  confidence: number;
  analysis_method: string;
  verification_status: string;
  created_at: string;
}

export interface ChangeAnalysis {
  id: string;
  project_id: string;
  repository_id: string | null;
  analysis_run_id: string | null;
  title: string;
  analysis_type: "commit" | "branch_compare" | "diff" | "pull_request";
  base_ref: string | null;
  head_ref: string | null;
  commit_sha: string | null;
  risk_score: number;
  risk_category: "low" | "medium" | "high" | "critical";
  confidence: number;
  modified_files: string[];
  changed_symbols: Array<{
    symbol_id: string;
    name: string;
    qualified_name: string;
    symbol_type: string;
    file_path: string;
    line_number: number;
  }>;
  affected_apis: Array<{
    endpoint_id: string | null;
    http_method: string;
    path: string;
    handler_name: string | null;
    file_path: string | null;
    line_number: number | null;
    impact_type: string;
  }>;
  affected_services: string[];
  affected_journeys: Array<{
    journey_id: string;
    name: string;
    criticality: Criticality;
    affected_steps: Array<{
      name: string;
      expected_endpoint: string;
      service_key: string | null;
      file_path: string | null;
      line_number: number | null;
    }>;
  }>;
  missing_tests: Array<{ file_path: string; reason: string }>;
  unresolved_dependencies: Array<{ target: string; file_path: string; line_number: number }>;
  recommended_tests: Array<{ action: string; priority: string; reason: string }>;
  risk_factors: RiskFactor[];
  ai_summary: string | null;
  created_at: string;
  findings?: ImpactFinding[];
}

export interface ContractFinding {
  severity: "breaking" | "warning";
  change_type: string;
  http_method: string;
  path: string;
  field_path: string | null;
  message: string;
  affected_consumers: Array<{
    consumer_type: string;
    name: string;
    file_path?: string | null;
    line_number?: number | null;
  }>;
  evidence_method: string;
  confidence: number;
}

export interface ContractTest {
  id: string;
  project_id: string;
  name: string;
  service_name: string | null;
  spec_format: string;
  base_version: string | null;
  target_version: string | null;
  status: "ingested" | "breaking" | "compatible" | "passed" | "failed";
  is_breaking: boolean;
  breaking_changes: ContractFinding[] | null;
  compatibility_warnings: ContractFinding[] | null;
  affected_consumers: Array<{
    consumer_type: string;
    name: string;
    file_path?: string | null;
    line_number?: number | null;
  }> | null;
  recommended_tests: Array<{
    name: string;
    method: string;
    path: string;
    priority: string;
    reason: string;
  }> | null;
  execution_results: Array<{
    test_name: string;
    http_method: string;
    path: string;
    status: "passed" | "failed";
    evidence_method: string;
    matched_file: string | null;
    matched_line: number | null;
    message: string;
  }> | null;
  evidence_method: string;
  last_executed_at: string | null;
  created_at: string;
  updated_at: string;
}

export type ScenarioType =
  | "service_unavailable"
  | "network_latency"
  | "request_timeout"
  | "database_unavailable"
  | "dependency_failure";

export interface SimulationRun {
  id: string;
  project_id: string;
  name: string;
  scenario_type: ScenarioType;
  target_service: string;
  target_environment: string;
  compose_file_path: string | null;
  latency_ms: number | null;
  timeout_seconds: number;
  memory_limit_mb: number;
  cpu_limit: number;
  approval_status: "pending_approval" | "approved" | "rejected";
  approved_by_id: string | null;
  approved_at: string | null;
  status: string;
  execution_mode: string;
  static_predictions: {
    evidence_method?: string;
    predicted_impacted_services?: string[];
    predicted_impacted_endpoints?: string[];
    predicted_impacted_journeys?: Array<{
      journey_id: string;
      name: string;
      criticality: Criticality;
      impacted_steps: string[];
    }>;
  } | null;
  assumptions: string[] | null;
  observed_results: {
    executed?: boolean;
    evidence_method?: string;
    observed_failures?: string[];
    note?: string;
    error?: string;
  } | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface ReportListItem {
  report_id: string;
  report_type: "change_analysis" | "project";
  title: string;
  project_id: string;
  project_name: string;
  risk_score: number | null;
  risk_category: string | null;
  created_at: string;
}

export interface AnalysisReport {
  report_id: string;
  report_type: string;
  generated_at: string;
  project_overview: {
    project_id: string;
    name: string;
    slug: string;
    criticality: string;
    default_branch: string;
    repositories_count: number;
    files_indexed: number;
  };
  architecture_summary: {
    services_discovered: string[];
    total_services: number;
    total_symbols: number;
    total_endpoints: number;
    total_dependencies: number;
    total_journeys: number;
  };
  changed_components: {
    modified_files: string[];
    changed_symbols: Array<{ name: string; file_path: string; line_number: number }>;
  };
  affected_services: string[];
  affected_apis: Array<{ http_method: string; path: string; impact_type: string }>;
  affected_business_journeys: Array<{ name: string; criticality: string }>;
  risk_assessment: {
    risk_score: number | null;
    risk_category: string;
    confidence: number | null;
    note?: string;
  };
  evidence: Array<{
    title: string;
    description: string;
    severity: string;
    file_path: string | null;
    line_number: number | null;
    analysis_method: string;
    confidence: number;
  }>;
  recommended_tests: Array<{ action: string; priority: string; reason: string }>;
  unresolved_dependencies: Array<{ target: string; file_path: string; line_number: number }>;
}
