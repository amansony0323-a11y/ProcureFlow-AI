export type DemoRole = 'REQUESTER' | 'PROCUREMENT_MANAGER' | 'ADMIN';

export type WorkflowStatus =
  | 'SUBMITTED'
  | 'EXTRACTING'
  | 'NEEDS_INFO'
  | 'VALIDATING'
  | 'POLICY_CHECK'
  | 'DUPLICATE_CHECK'
  | 'QUOTING'
  | 'PENDING_APPROVAL'
  | 'APPROVED'
  | 'REJECTED'
  | 'PO_GENERATED'
  | 'FAILED';

export interface Vendor {
  id: number;
  name: string;
  email: string;
  rating: string | number;
  status: 'ACTIVE' | 'INACTIVE';
  standard_delivery_days: number;
  standard_unit_price: string | number;
  base_product: string;
}

export interface VendorQuote {
  id: number;
  request_id: string;
  vendor_id: number;
  vendor_name?: string;
  quote_reference: string;
  product_name: string;
  unit_price: string | number;
  total_price: string | number;
  delivery_days: number;
  vendor_rating: string | number;
  vendor_status: string;
  compliance_score: string | number;
  price_score: string | number;
  delivery_score: string | number;
  rating_score: string | number;
  total_score: string | number;
  is_recommended: boolean;
  recommendation_reason?: string;
  is_flagged_suspicious: boolean;
  suspicion_reason?: string;
  quote_date: string;
}

export interface Approval {
  id: number;
  request_id: string;
  approver_name: string;
  approver_role: DemoRole;
  decision: 'APPROVED' | 'REJECTED' | 'NEEDS_INFO';
  comments: string;
  decided_at: string;
}

export interface PurchaseOrder {
  id: number;
  po_number: string;
  request_id: string;
  vendor_id: number;
  vendor_name: string;
  item_name: string;
  quantity: number;
  unit_price: string | number;
  total_amount: string | number;
  delivery_estimate_days: number;
  approver_name: string;
  pdf_path: string;
  status: string;
  terms_and_conditions: string;
  watermark_text: string;
  issued_at: string;
}

export interface RequestDocument {
  id: number;
  file_name: string;
  file_type: string;
  file_size_bytes: number;
  extraction_source: string;
  extracted_text?: string;
  extracted_fields_json?: Record<string, any>;
  created_at: string;
}

export interface WorkflowExecution {
  id: number;
  request_id: string;
  current_step: string;
  step_status: string;
  error_message?: string;
  retry_count: number;
  max_retries: number;
  idempotency_key: string;
  executed_at: string;
}

export interface PurchaseRequest {
  id: string;
  title: string;
  item_name?: string | null;
  description?: string | null;
  quantity?: number | null;
  department?: string | null;
  estimated_unit_price?: string | number | null;
  total_budget?: string | number | null;
  estimated_total_cost?: string | number | null;
  required_delivery_date?: string | null;
  business_justification?: string | null;
  requester_name?: string | null;
  requester_email?: string | null;
  priority: 'LOW' | 'MEDIUM' | 'HIGH' | 'URGENT';
  status: WorkflowStatus;
  missing_fields: string[];
  policy_violations: string[];
  policy_warnings: string[];
  escalation_reasons: string[];
  duplicate_detected: boolean;
  duplicate_of_id?: string | null;
  recommended_vendor_id?: number | null;
  ai_analysis?: string | null;
  is_simulated_scenario: boolean;
  simulation_type?: string | null;
  workflow_started_at?: string | null;
  workflow_completed_at?: string | null;
  processing_duration_seconds?: string | number | null;
  created_at: string;
  updated_at: string;
  documents: RequestDocument[];
  quotes: VendorQuote[];
  approvals: Approval[];
  purchase_order?: PurchaseOrder | null;
  workflow_executions: WorkflowExecution[];
}

export interface AuditLog {
  id: number;
  request_id?: string | null;
  event_type: string;
  actor: string;
  description: string;
  metadata_json?: Record<string, any>;
  created_at: string;
}

export interface DashboardMetrics {
  total_requests: number;
  processing_requests: number;
  pending_approvals: number;
  completed_pos: number;
  exceptions_detected: number;
  duplicates_prevented: number;
  vendor_failures_recovered: number;
  human_approvals_count: number;
  manual_interventions_count: number;
  average_processing_time_seconds: number;
  manual_baseline_hours_per_request: number;
  estimated_time_saved_hours: number;
  automation_success_rate: number;
  status_distribution: { status: string; count: number }[];
  monthly_spending: { month: string; committed_spend: number; pipeline_spend: number }[];
  vendor_comparison_summary: {
    vendor_name: string;
    status: string;
    rating: number;
    delivery_days: number;
    avg_unit_price: number;
    avg_score: number;
    quotes_count: number;
    recommended_count: number;
  }[];
  recent_activity: {
    newly_submitted: any[];
    awaiting_approval: any[];
    completed_pos: any[];
    recent_exceptions: any[];
  };
}

export interface PolicySettings {
  approval_threshold_manager: number;
  approval_threshold_admin: number;
  manual_processing_time_hours: number;
  suspicious_price_deviation_high: number;
  suspicious_price_deviation_low: number;
  duplicate_action: string;
  max_vendor_retries: number;
  department_budgets: Record<string, number>;
  active_failure_simulation?: string | null;
}
