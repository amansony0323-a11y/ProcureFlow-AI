from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional, Any, Dict
from pydantic import BaseModel, Field, field_validator


class UserBase(BaseModel):
    email: str
    full_name: str
    role: str
    department: str


class UserResponse(UserBase):
    id: int
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class PurchaseRequestCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    item_name: Optional[str] = Field(default=None, max_length=255)
    description: Optional[str] = None
    quantity: Optional[int] = Field(default=None, description="Quantity must be greater than zero")
    department: Optional[str] = None
    estimated_unit_price: Optional[Decimal] = Field(default=None, description="Estimated unit price must be positive")
    total_budget: Optional[Decimal] = Field(default=None, description="Total budget must be positive")
    required_delivery_date: Optional[date] = None
    business_justification: Optional[str] = None
    requester_name: Optional[str] = None
    requester_email: Optional[str] = "requester@procureflow.corp"
    priority: str = Field("MEDIUM", description="LOW, MEDIUM, HIGH, URGENT")
    simulation_type: Optional[str] = None
    allow_incomplete: bool = Field(default=False, description="Allow saving incomplete draft/document request to enter NEEDS_INFO")
    idempotency_key: Optional[str] = None

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, v: str) -> str:
        allowed = {"LOW", "MEDIUM", "HIGH", "URGENT"}
        upper = (v or "MEDIUM").upper()
        if upper not in allowed:
            raise ValueError(f"Priority must be one of {allowed}")
        return upper

    @field_validator("quantity")
    @classmethod
    def validate_quantity(cls, v: Optional[int], info) -> Optional[int]:
        if v is not None and v <= 0:
            raise ValueError("Quantity must be greater than zero")
        return v

    @field_validator("estimated_unit_price", "total_budget")
    @classmethod
    def validate_positive_money(cls, v: Optional[Decimal]) -> Optional[Decimal]:
        if v is not None and v <= Decimal("0.00"):
            raise ValueError("Monetary values must be positive")
        return v


class PurchaseRequestUpdate(BaseModel):
    title: Optional[str] = None
    item_name: Optional[str] = None
    description: Optional[str] = None
    quantity: Optional[int] = None
    department: Optional[str] = None
    estimated_unit_price: Optional[Decimal] = None
    total_budget: Optional[Decimal] = None
    required_delivery_date: Optional[date] = None
    business_justification: Optional[str] = None
    requester_name: Optional[str] = None
    priority: Optional[str] = None
    simulation_type: Optional[str] = None

    @field_validator("quantity")
    @classmethod
    def validate_quantity(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v <= 0:
            raise ValueError("Quantity must be greater than zero")
        return v

    @field_validator("estimated_unit_price", "total_budget")
    @classmethod
    def validate_positive_money(cls, v: Optional[Decimal]) -> Optional[Decimal]:
        if v is not None and v <= Decimal("0.00"):
            raise ValueError("Monetary values must be positive")
        return v


class VendorBase(BaseModel):
    id: int
    name: str
    email: str
    rating: Decimal
    status: str
    standard_delivery_days: int
    standard_unit_price: Decimal
    base_product: str

    class Config:
        from_attributes = True


class VendorStatusUpdate(BaseModel):
    status: str = Field(..., description="ACTIVE or INACTIVE")

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        upper = v.upper()
        if upper not in {"ACTIVE", "INACTIVE"}:
            raise ValueError("Status must be ACTIVE or INACTIVE")
        return upper


class VendorQuoteResponse(BaseModel):
    id: int
    request_id: str
    vendor_id: int
    vendor_name: Optional[str] = None
    quote_reference: str
    product_name: str
    unit_price: Decimal
    total_price: Decimal
    delivery_days: int
    vendor_rating: Decimal
    vendor_status: str
    compliance_score: Decimal
    price_score: Decimal
    delivery_score: Decimal
    rating_score: Decimal
    total_score: Decimal
    is_recommended: bool
    recommendation_reason: Optional[str] = None
    is_flagged_suspicious: bool
    suspicion_reason: Optional[str] = None
    quote_date: datetime

    class Config:
        from_attributes = True


class ApprovalCreate(BaseModel):
    approver_name: str = Field(..., min_length=1)
    approver_role: str = Field(..., description="REQUESTER, PROCUREMENT_MANAGER, ADMIN")
    decision: str = Field(..., description="APPROVED, REJECTED, NEEDS_INFO")
    comments: str = Field(..., min_length=3, description="Written reason or justification required")

    @field_validator("decision")
    @classmethod
    def validate_decision(cls, v: str) -> str:
        allowed = {"APPROVED", "REJECTED", "NEEDS_INFO"}
        if v.upper() not in allowed:
            raise ValueError(f"Decision must be one of {allowed}")
        return v.upper()


class ApprovalResponse(BaseModel):
    id: int
    request_id: str
    approver_name: str
    approver_role: str
    decision: str
    comments: str
    decided_at: datetime

    class Config:
        from_attributes = True


class PurchaseOrderResponse(BaseModel):
    id: int
    po_number: str
    request_id: str
    vendor_id: int
    vendor_name: str
    item_name: str
    quantity: int
    unit_price: Decimal
    total_amount: Decimal
    delivery_estimate_days: int
    approver_name: str
    pdf_path: str
    status: str
    terms_and_conditions: str
    watermark_text: str
    issued_at: datetime

    class Config:
        from_attributes = True


class AuditLogResponse(BaseModel):
    id: int
    request_id: Optional[str] = None
    event_type: str
    actor: str
    description: str
    metadata_json: Optional[Dict[str, Any]] = None
    created_at: datetime

    class Config:
        from_attributes = True


class WorkflowExecutionResponse(BaseModel):
    id: int
    request_id: str
    current_step: str
    step_status: str
    error_message: Optional[str] = None
    retry_count: int
    max_retries: int
    idempotency_key: str
    executed_at: datetime

    class Config:
        from_attributes = True


class RequestDocumentResponse(BaseModel):
    id: int
    file_name: str
    file_type: str
    file_size_bytes: int
    extraction_source: str
    extracted_text: Optional[str] = None
    extracted_fields_json: Optional[Dict[str, Any]] = None
    created_at: datetime

    class Config:
        from_attributes = True


class PurchaseRequestResponse(BaseModel):
    id: str
    title: str
    item_name: Optional[str] = None
    description: Optional[str] = None
    quantity: Optional[int] = None
    department: Optional[str] = None
    estimated_unit_price: Optional[Decimal] = None
    total_budget: Optional[Decimal] = None
    estimated_total_cost: Optional[Decimal] = None
    required_delivery_date: Optional[date] = None
    business_justification: Optional[str] = None
    requester_name: Optional[str] = None
    requester_email: Optional[str] = None
    priority: str
    status: str
    missing_fields: Optional[List[str]] = []
    policy_violations: Optional[List[str]] = []
    policy_warnings: Optional[List[str]] = []
    escalation_reasons: Optional[List[str]] = []
    duplicate_detected: bool = False
    duplicate_of_id: Optional[str] = None
    recommended_vendor_id: Optional[int] = None
    ai_analysis: Optional[str] = None
    is_simulated_scenario: bool = False
    simulation_type: Optional[str] = None
    workflow_started_at: Optional[datetime] = None
    workflow_completed_at: Optional[datetime] = None
    processing_duration_seconds: Optional[Decimal] = None
    created_at: datetime
    updated_at: datetime

    documents: List[RequestDocumentResponse] = []
    quotes: List[VendorQuoteResponse] = []
    approvals: List[ApprovalResponse] = []
    purchase_order: Optional[PurchaseOrderResponse] = None
    workflow_executions: List[WorkflowExecutionResponse] = []

    class Config:
        from_attributes = True


class DashboardMetricsResponse(BaseModel):
    total_requests: int
    processing_requests: int
    pending_approvals: int
    completed_pos: int
    exceptions_detected: int
    duplicates_prevented: int
    vendor_failures_recovered: int
    human_approvals_count: int
    manual_interventions_count: int
    average_processing_time_seconds: float
    manual_baseline_hours_per_request: float
    estimated_time_saved_hours: float
    automation_success_rate: float
    status_distribution: List[Dict[str, Any]]
    monthly_spending: List[Dict[str, Any]]
    vendor_comparison_summary: List[Dict[str, Any]]
    recent_activity: Dict[str, List[Dict[str, Any]]]


class PolicySettingsPayload(BaseModel):
    approval_threshold_manager: float
    approval_threshold_admin: float
    manual_processing_time_hours: float
    suspicious_price_deviation_high: float
    suspicious_price_deviation_low: float
    duplicate_action: str
    max_vendor_retries: int
    department_budgets: Dict[str, float]
    active_failure_simulation: Optional[str] = None


class SimulationScenarioRequest(BaseModel):
    scenario: str = Field(
        ...,
        description="NORMAL, TIMEOUT, INCOMPLETE_QUOTE, INACTIVE_VENDOR, MISSING_INFO, BUDGET_EXCEEDED, DUPLICATE, SUSPICIOUS_QUOTE",
    )
