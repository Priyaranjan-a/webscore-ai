export interface ScanStep {
  key: string;
  label: string;
  status: 'pending' | 'running' | 'completed' | 'warning' | 'failed';
  detail?: string | null;
}

export interface ScanStatusResponse {
  scan_id: string;
  url: string;
  domain: string;
  site_name: string;
  status: 'queued' | 'running' | 'completed' | 'failed';
  current_step: string;
  progress: number;
  steps: ScanStep[];
  error_message?: string | null;
  created_at: string;
  completed_at?: string | null;
}

export interface EngineStatus {
  openai_configured: boolean;
  openai_model: string;
  openai_vision_model: string;
  pagespeed_key_configured: boolean;
  database_type: string;
  playwright_browser: string;
  axe_core_bundled: boolean;
  lighthouse_cli_available: boolean;
  max_concurrent_scans: number;
}

export interface HistoryItem {
  scan_id: string;
  url: string;
  domain: string;
  site_name: string;
  category: string;
  overall_score: number | null;
  grade: string;
  score_is_partial: boolean;
  status: string;
  created_at: string;
}

export interface ScoreBreakdownItem {
  key: string;
  label: string;
  score: number | null;
  weight: number;
  effective_weight: number;
  contribution: number;
  available: boolean;
  reason?: string | null;
}

export interface SeoFinding {
  check_key: string;
  title: string;
  status: 'passed' | 'warning' | 'failed' | 'info';
  value?: string | null;
  message: string;
  recommendation?: string | null;
  details?: Record<string, any>;
}

export interface ViewportResult {
  key: string;
  label: string;
  width: number;
  height: number;
  is_mobile: boolean;
  has_horizontal_overflow: boolean;
  overflow_px: number;
  overflowing_elements: string[];
  visible_text_count: number;
  small_text_count: number;
  total_tap_targets: number;
  small_tap_targets: number;
  oversized_images: number;
  nav_overflows: boolean;
  has_viewport_meta: boolean;
  issues: string[];
}

export interface AccessibilityViolation {
  rule_id: string;
  impact: 'critical' | 'serious' | 'moderate' | 'minor';
  description: string;
  help: string;
  help_url?: string | null;
  nodes_count: number;
  sample_nodes: Array<{
    target?: string[];
    html?: string;
    failureSummary?: string;
  }>;
  wcag_tags: string[];
}

export interface Recommendation {
  priority: 'Critical' | 'High' | 'Medium' | 'Low';
  category: string;
  title: string;
  what_is_wrong: string;
  why_it_matters: string;
  user_impact: string;
  how_to_fix: string;
  fix_order: number;
  code_example?: string | null;
  code_language?: string | null;
  source: string;
}

export interface ScanResultFull {
  scan_id: string;
  url: string;
  domain: string;
  site_name: string;
  status: string;
  created_at: string;
  completed_at?: string | null;
  scan_duration_seconds?: number | null;
  classification: {
    category: string;
    purpose: string;
    industry: string;
    target_audience: string;
    confidence: number | null;
    source: string;
    note?: string | null;
  };
  overall: {
    score: number | null;
    grade: string;
    is_partial: boolean;
    active_weight_pct: number;
    unavailable_categories: string[];
    note: string;
    breakdown: ScoreBreakdownItem[];
    strengths: string[];
    weaknesses: string[];
  };
  ui_ux: {
    available: boolean;
    score: number | null;
    reason?: string | null;
    source?: string;
    criteria_scores?: Record<string, number>;
    positive_observations?: string[];
    design_problems?: string[];
    interaction_testing_needed?: string[];
    recommendations?: string[];
    suggested_colors?: Array<{ name: string; hex: string; usage: string }>;
    typography_suggestions?: string[];
    design_signals?: Record<string, any>;
  };
  performance: {
    source: string;
    field_data_available: boolean;
    field_source?: string | null;
    performance_score: number | null;
    lcp_ms: number | null;
    fcp_ms: number | null;
    cls: number | null;
    tbt_ms: number | null;
    ttfb_ms: number | null;
    inp_ms: number | null;
    speed_index_ms: number | null;
    dom_content_loaded_ms: number | null;
    load_time_ms: number | null;
    field_metrics?: Record<string, any>;
    resources?: Record<string, number>;
    problems?: Array<{ title: string; detail: string; severity: string }>;
    improvements?: string[];
    notes?: string | null;
  };
  seo: {
    score: number | null;
    passed_count: number;
    warning_count: number;
    failed_count: number;
    internal_links_count: number;
    external_links_count: number;
    broken_links: Array<{ url: string; status: number }>;
    findings: SeoFinding[];
  };
  mobile: {
    available?: boolean;
    score: number | null;
    reason?: string | null;
    has_viewport_meta?: boolean;
    overflow_viewports?: string[];
    viewports?: ViewportResult[];
    issues?: string[];
  };
  accessibility: {
    available: boolean;
    score: number | null;
    reason?: string | null;
    axe_version?: string | null;
    passes_count: number;
    incomplete_count: number;
    summary: {
      critical?: number;
      serious?: number;
      moderate?: number;
      minor?: number;
      total_violations?: number;
      total_nodes?: number;
    };
    disclaimer: string;
    violations: AccessibilityViolation[];
  };
  recommendations: Recommendation[];
  recommendations_source: string;
  enhancements?: EnhancementReport;
  screenshots: Record<string, string | null>;
  metadata: Record<string, any>;
  has_pdf: boolean;
}

export interface EnhancementItem {
  key: string;
  group: string;
  title: string;
  status: 'present' | 'partial' | 'missing';
  impact: 'High' | 'Medium' | 'Low';
  why: string;
  how: string;
  current_value?: string | null;
  snippet?: string | null;
  snippet_lang?: string;
}

export interface EnhancementReport {
  available: boolean;
  score: number | null;
  total_checks: number;
  present_count: number;
  partial_count: number;
  missing_count: number;
  headers_inspected?: boolean;
  groups: string[];
  items: EnhancementItem[];
  top_additions: EnhancementItem[];
}
