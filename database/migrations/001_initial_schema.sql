-- ProcureFlow AI Initial Database Schema
-- Compatible with PostgreSQL (Supabase); local SQLite tables are auto-created via SQLAlchemy

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    full_name VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL,
    department VARCHAR(100) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS policy_settings (
    id SERIAL PRIMARY KEY,
    key VARCHAR(100) NOT NULL UNIQUE,
    value_json TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS vendors (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL UNIQUE,
    email VARCHAR(255) NOT NULL,
    rating NUMERIC(3, 2) NOT NULL,
    status VARCHAR(50) DEFAULT 'ACTIVE',
    standard_delivery_days INTEGER DEFAULT 5,
    standard_unit_price NUMERIC(14, 2) NOT NULL,
    base_product VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS purchase_requests (
    id VARCHAR(50) PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    item_name VARCHAR(255),
    description TEXT,
    quantity INTEGER,
    department VARCHAR(100),
    estimated_unit_price NUMERIC(14, 2),
    total_budget NUMERIC(14, 2),
    estimated_total_cost NUMERIC(14, 2),
    required_delivery_date DATE,
    business_justification TEXT,
    requester_name VARCHAR(255),
    requester_email VARCHAR(255),
    priority VARCHAR(50) DEFAULT 'MEDIUM',
    status VARCHAR(50) DEFAULT 'SUBMITTED',
    missing_fields TEXT,
    policy_violations TEXT,
    policy_warnings TEXT,
    escalation_reasons TEXT,
    duplicate_detected BOOLEAN DEFAULT FALSE,
    duplicate_of_id VARCHAR(50) REFERENCES purchase_requests(id),
    recommended_vendor_id INTEGER REFERENCES vendors(id),
    ai_analysis TEXT,
    is_simulated_scenario BOOLEAN DEFAULT FALSE,
    simulation_type VARCHAR(50),
    idempotency_key VARCHAR(255) UNIQUE,
    workflow_started_at TIMESTAMP,
    workflow_completed_at TIMESTAMP,
    processing_duration_seconds NUMERIC(10, 3),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS request_documents (
    id SERIAL PRIMARY KEY,
    request_id VARCHAR(50) NOT NULL REFERENCES purchase_requests(id) ON DELETE CASCADE,
    file_name VARCHAR(255) NOT NULL,
    file_type VARCHAR(50) NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    storage_path VARCHAR(500) NOT NULL,
    extracted_text TEXT,
    extracted_fields_json TEXT,
    extraction_source VARCHAR(50) DEFAULT 'RULE_BASED_FALLBACK',
    raw_ai_response TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS vendor_quotes (
    id SERIAL PRIMARY KEY,
    request_id VARCHAR(50) NOT NULL REFERENCES purchase_requests(id) ON DELETE CASCADE,
    vendor_id INTEGER NOT NULL REFERENCES vendors(id),
    quote_reference VARCHAR(100) NOT NULL,
    product_name VARCHAR(255) NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL,
    total_price NUMERIC(14, 2) NOT NULL,
    delivery_days INTEGER NOT NULL,
    vendor_rating NUMERIC(3, 2) NOT NULL,
    vendor_status VARCHAR(50) NOT NULL,
    compliance_score NUMERIC(5, 2) DEFAULT 100.0,
    price_score NUMERIC(5, 2) DEFAULT 0.0,
    delivery_score NUMERIC(5, 2) DEFAULT 0.0,
    rating_score NUMERIC(5, 2) DEFAULT 0.0,
    total_score NUMERIC(5, 2) DEFAULT 0.0,
    is_recommended BOOLEAN DEFAULT FALSE,
    recommendation_reason TEXT,
    is_flagged_suspicious BOOLEAN DEFAULT FALSE,
    suspicion_reason TEXT,
    quote_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS approvals (
    id SERIAL PRIMARY KEY,
    request_id VARCHAR(50) NOT NULL REFERENCES purchase_requests(id) ON DELETE CASCADE,
    approver_name VARCHAR(255) NOT NULL,
    approver_role VARCHAR(50) NOT NULL,
    decision VARCHAR(50) NOT NULL,
    comments TEXT NOT NULL,
    decided_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS purchase_orders (
    id SERIAL PRIMARY KEY,
    po_number VARCHAR(50) NOT NULL UNIQUE,
    request_id VARCHAR(50) NOT NULL UNIQUE REFERENCES purchase_requests(id),
    vendor_id INTEGER NOT NULL REFERENCES vendors(id),
    vendor_name VARCHAR(255) NOT NULL,
    item_name VARCHAR(255) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL,
    delivery_estimate_days INTEGER NOT NULL,
    approver_name VARCHAR(255) NOT NULL,
    pdf_path VARCHAR(500) NOT NULL,
    status VARCHAR(50) DEFAULT 'ISSUED',
    terms_and_conditions TEXT NOT NULL,
    watermark_text VARCHAR(255) DEFAULT 'SIMULATED â€” NOT A REAL PURCHASE ORDER',
    issued_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    request_id VARCHAR(50) REFERENCES purchase_requests(id) ON DELETE CASCADE,
    event_type VARCHAR(100) NOT NULL,
    actor VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    metadata_json TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS workflow_executions (
    id SERIAL PRIMARY KEY,
    request_id VARCHAR(50) NOT NULL REFERENCES purchase_requests(id) ON DELETE CASCADE,
    current_step VARCHAR(100) NOT NULL,
    step_status VARCHAR(50) NOT NULL,
    error_message TEXT,
    retry_count INTEGER DEFAULT 0,
    max_retries INTEGER DEFAULT 3,
    idempotency_key VARCHAR(255) NOT NULL UNIQUE,
    executed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_pr_status ON purchase_requests(status);
CREATE INDEX IF NOT EXISTS ix_pr_dept_status ON purchase_requests(department, status);
CREATE INDEX IF NOT EXISTS ix_audit_request ON audit_logs(request_id);
CREATE INDEX IF NOT EXISTS ix_audit_event ON audit_logs(event_type);
