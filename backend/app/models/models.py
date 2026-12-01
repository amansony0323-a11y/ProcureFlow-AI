from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Text, Numeric, Date, DateTime,
    Boolean, ForeignKey, JSON, UniqueConstraint, Index
)
from sqlalchemy.orm import relationship
from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False)  # REQUESTER, PROCUREMENT_MANAGER, ADMIN
    department = Column(String(100), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class PolicySetting(Base):
    """Non-secret runtime policy & demo benchmark configuration."""
    __tablename__ = "policy_settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(100), unique=True, nullable=False, index=True)
    value_json = Column(JSON, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class PurchaseRequest(Base):
    __tablename__ = "purchase_requests"

    id = Column(String(50), primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    item_name = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    quantity = Column(Integer, nullable=True)
    department = Column(String(100), nullable=True)
    estimated_unit_price = Column(Numeric(14, 2), nullable=True)
    total_budget = Column(Numeric(14, 2), nullable=True)
    estimated_total_cost = Column(Numeric(14, 2), nullable=True)
    required_delivery_date = Column(Date, nullable=True)
    business_justification = Column(Text, nullable=True)
    requester_name = Column(String(255), nullable=True)
    requester_email = Column(String(255), nullable=True)
    priority = Column(String(50), default="MEDIUM")  # LOW, MEDIUM, HIGH, URGENT

    # Workflow state
    status = Column(String(50), default="SUBMITTED", index=True)

    # Validation & Analysis
    missing_fields = Column(JSON, default=list)
    policy_violations = Column(JSON, default=list)
    policy_warnings = Column(JSON, default=list)
    escalation_reasons = Column(JSON, default=list)
    duplicate_detected = Column(Boolean, default=False)
    duplicate_of_id = Column(String(50), ForeignKey("purchase_requests.id"), nullable=True)

    # Recommendation & AI Summary
    recommended_vendor_id = Column(Integer, ForeignKey("vendors.id"), nullable=True)
    ai_analysis = Column(Text, nullable=True)

    # Simulation & Reliability
    is_simulated_scenario = Column(Boolean, default=False)
    simulation_type = Column(String(50), nullable=True)
    idempotency_key = Column(String(255), unique=True, nullable=True, index=True)
    workflow_started_at = Column(DateTime, nullable=True)
    workflow_completed_at = Column(DateTime, nullable=True)
    processing_duration_seconds = Column(Numeric(10, 3), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    documents = relationship("RequestDocument", back_populates="purchase_request", cascade="all, delete-orphan")
    quotes = relationship("VendorQuote", back_populates="purchase_request", cascade="all, delete-orphan")
    approvals = relationship("Approval", back_populates="purchase_request", cascade="all, delete-orphan")
    purchase_order = relationship("PurchaseOrder", back_populates="purchase_request", uselist=False)
    audit_logs = relationship("AuditLog", back_populates="purchase_request", cascade="all, delete-orphan")
    workflow_executions = relationship("WorkflowExecution", back_populates="purchase_request", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_pr_dept_status", "department", "status"),
    )


class RequestDocument(Base):
    __tablename__ = "request_documents"

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(String(50), ForeignKey("purchase_requests.id"), nullable=False, index=True)
    file_name = Column(String(255), nullable=False)
    file_type = Column(String(50), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    storage_path = Column(String(500), nullable=False)
    extracted_text = Column(Text, nullable=True)
    extracted_fields_json = Column(JSON, default=dict)
    extraction_source = Column(String(50), default="RULE_BASED_FALLBACK")
    raw_ai_response = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    purchase_request = relationship("PurchaseRequest", back_populates="documents")


class Vendor(Base):
    __tablename__ = "vendors"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), unique=True, index=True, nullable=False)
    email = Column(String(255), nullable=False)
    rating = Column(Numeric(3, 2), nullable=False)
    status = Column(String(50), default="ACTIVE")  # ACTIVE, INACTIVE
    standard_delivery_days = Column(Integer, default=5)
    standard_unit_price = Column(Numeric(14, 2), nullable=False)
    base_product = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    quotes = relationship("VendorQuote", back_populates="vendor")


class VendorQuote(Base):
    __tablename__ = "vendor_quotes"

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(String(50), ForeignKey("purchase_requests.id"), nullable=False, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id"), nullable=False)
    quote_reference = Column(String(100), nullable=False)
    product_name = Column(String(255), nullable=False)
    unit_price = Column(Numeric(14, 2), nullable=False)
    total_price = Column(Numeric(14, 2), nullable=False)
    delivery_days = Column(Integer, nullable=False)
    vendor_rating = Column(Numeric(3, 2), nullable=False)
    vendor_status = Column(String(50), nullable=False)

    compliance_score = Column(Numeric(5, 2), default=100.0)
    price_score = Column(Numeric(5, 2), default=0.0)
    delivery_score = Column(Numeric(5, 2), default=0.0)
    rating_score = Column(Numeric(5, 2), default=0.0)
    total_score = Column(Numeric(5, 2), default=0.0)

    is_recommended = Column(Boolean, default=False)
    recommendation_reason = Column(Text, nullable=True)
    is_flagged_suspicious = Column(Boolean, default=False)
    suspicion_reason = Column(Text, nullable=True)

    quote_date = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)

    purchase_request = relationship("PurchaseRequest", back_populates="quotes")
    vendor = relationship("Vendor", back_populates="quotes")


class Approval(Base):
    __tablename__ = "approvals"

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(String(50), ForeignKey("purchase_requests.id"), nullable=False, index=True)
    approver_name = Column(String(255), nullable=False)
    approver_role = Column(String(50), nullable=False)
    decision = Column(String(50), nullable=False)  # APPROVED, REJECTED, NEEDS_INFO
    comments = Column(Text, nullable=False)
    decided_at = Column(DateTime, default=datetime.utcnow)

    purchase_request = relationship("PurchaseRequest", back_populates="approvals")


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id = Column(Integer, primary_key=True, index=True)
    po_number = Column(String(50), unique=True, index=True, nullable=False)
    request_id = Column(String(50), ForeignKey("purchase_requests.id"), unique=True, nullable=False)
    vendor_id = Column(Integer, ForeignKey("vendors.id"), nullable=False)
    vendor_name = Column(String(255), nullable=False)
    item_name = Column(String(255), nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(14, 2), nullable=False)
    total_amount = Column(Numeric(14, 2), nullable=False)
    delivery_estimate_days = Column(Integer, nullable=False)
    approver_name = Column(String(255), nullable=False)
    pdf_path = Column(String(500), nullable=False)
    status = Column(String(50), default="ISSUED")
    terms_and_conditions = Column(Text, nullable=False)
    watermark_text = Column(String(255), default="SIMULATED — NOT A REAL PURCHASE ORDER")
    issued_at = Column(DateTime, default=datetime.utcnow)

    purchase_request = relationship("PurchaseRequest", back_populates="purchase_order")
    vendor = relationship("Vendor")

    __table_args__ = (
        UniqueConstraint("request_id", name="uq_po_request_id"),
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(String(50), ForeignKey("purchase_requests.id"), nullable=True, index=True)
    event_type = Column(String(100), nullable=False, index=True)
    actor = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    metadata_json = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    purchase_request = relationship("PurchaseRequest", back_populates="audit_logs")


class WorkflowExecution(Base):
    __tablename__ = "workflow_executions"

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(String(50), ForeignKey("purchase_requests.id"), nullable=False, index=True)
    current_step = Column(String(100), nullable=False)
    step_status = Column(String(50), nullable=False)  # PENDING, RUNNING, SUCCESS, FAILED
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    idempotency_key = Column(String(255), unique=True, index=True, nullable=False)
    executed_at = Column(DateTime, default=datetime.utcnow)

    purchase_request = relationship("PurchaseRequest", back_populates="workflow_executions")
