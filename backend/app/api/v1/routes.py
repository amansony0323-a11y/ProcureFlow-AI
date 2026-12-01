import os
import uuid
from datetime import datetime, date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Header, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import text
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import get_db
from app.models.models import (
    PurchaseRequest,
    RequestDocument,
    Vendor,
    VendorQuote,
    PurchaseOrder,
    AuditLog,
    User,
)
from app.schemas.schemas import (
    PurchaseRequestCreate,
    PurchaseRequestUpdate,
    PurchaseRequestResponse,
    VendorBase,
    VendorStatusUpdate,
    VendorQuoteResponse,
    ApprovalCreate,
    ApprovalResponse,
    PurchaseOrderResponse,
    AuditLogResponse,
    DashboardMetricsResponse,
    PolicySettingsPayload,
    SimulationScenarioRequest,
    UserResponse,
)
from app.services.audit_service import audit_service
from app.services.document_service import document_service
from app.services.gemini_service import gemini_service
from app.services.vendor_service import vendor_service
from app.services.approval_service import approval_service
from app.services.po_service import po_service
from app.services.metrics_service import metrics_service
from app.services.settings_service import settings_service
from app.services.seed_service import seed_service
from app.workflow.engine import workflow_engine

router = APIRouter()


def _load_request_or_404(db: Session, request_id: str) -> PurchaseRequest:
    pr = (
        db.query(PurchaseRequest)
        .options(
            joinedload(PurchaseRequest.documents),
            joinedload(PurchaseRequest.quotes),
            joinedload(PurchaseRequest.approvals),
            joinedload(PurchaseRequest.purchase_order),
            joinedload(PurchaseRequest.workflow_executions),
        )
        .filter(PurchaseRequest.id == request_id)
        .first()
    )
    if not pr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Purchase request '{request_id}' not found.")
    return pr


def _attach_vendor_names(db: Session, quotes: List[VendorQuote]) -> List[dict]:
    vendors = {v.id: v.name for v in db.query(Vendor).all()}
    result = []
    for q in quotes:
        item = VendorQuoteResponse.model_validate(q).model_dump()
        item["vendor_name"] = vendors.get(q.vendor_id, f"Vendor #{q.vendor_id}")
        result.append(item)
    return result


def _serialize_request(db: Session, pr: PurchaseRequest) -> dict:
    data = PurchaseRequestResponse.model_validate(pr).model_dump()
    data["quotes"] = _attach_vendor_names(db, pr.quotes)
    return data


@router.get("/health", tags=["System"])
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database health check failed: {exc}",
        )
    return {
        "status": "healthy",
        "database": "connected",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "gemini_configured": gemini_service.is_configured(),
        "gemini_model": settings.GEMINI_MODEL,
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("/users", response_model=List[UserResponse], tags=["System"])
def list_demo_users(db: Session = Depends(get_db)):
    seed_service.ensure_base_entities(db)
    return db.query(User).order_by(User.id.asc()).all()


@router.post("/requests", status_code=status.HTTP_201_CREATED, tags=["Purchase Requests"])
def create_purchase_request(
    payload: PurchaseRequestCreate,
    auto_process: bool = Query(default=False, description="Optionally run workflow immediately"),
    db: Session = Depends(get_db),
):
    if payload.idempotency_key:
        existing = db.query(PurchaseRequest).filter(
            PurchaseRequest.idempotency_key == payload.idempotency_key
        ).first()
        if existing:
            return _serialize_request(db, _load_request_or_404(db, existing.id))

    if not payload.allow_incomplete:
        missing = []
        if not payload.item_name or not payload.item_name.strip():
            missing.append("item_name")
        if payload.quantity is None:
            missing.append("quantity")
        if not payload.department or not payload.department.strip():
            missing.append("department")
        if payload.estimated_unit_price is None:
            missing.append("estimated_unit_price")
        if payload.total_budget is None:
            missing.append("total_budget")
        if not payload.requester_name or not payload.requester_name.strip():
            missing.append("requester_name")
        if missing:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Missing mandatory fields: {', '.join(missing)}",
            )

    policy_cfg = settings_service.get_policy_config(db)
    active_sim = payload.simulation_type or policy_cfg.get("active_failure_simulation")

    req_id = f"PR-{datetime.utcnow().year}-{uuid.uuid4().hex[:6].upper()}"
    pr = PurchaseRequest(
        id=req_id,
        title=payload.title,
        item_name=payload.item_name,
        description=payload.description,
        quantity=payload.quantity,
        department=payload.department,
        estimated_unit_price=payload.estimated_unit_price,
        total_budget=payload.total_budget,
        required_delivery_date=payload.required_delivery_date,
        business_justification=payload.business_justification,
        requester_name=payload.requester_name,
        requester_email=payload.requester_email,
        priority=payload.priority,
        status="SUBMITTED",
        is_simulated_scenario=bool(active_sim),
        simulation_type=active_sim,
        idempotency_key=payload.idempotency_key,
    )
    db.add(pr)
    db.commit()
    db.refresh(pr)

    audit_service.log(
        db=db,
        request_id=pr.id,
        event_type="REQUEST_SUBMITTED",
        actor=pr.requester_name or "Requester",
        description=f"Purchase request '{pr.title}' submitted for department '{pr.department or 'Unspecified'}'.",
        metadata={"quantity": pr.quantity, "simulation_type": active_sim},
    )

    if auto_process:
        pr = workflow_engine.process_request(db, pr)

    return _serialize_request(db, _load_request_or_404(db, pr.id))


@router.get("/requests", tags=["Purchase Requests"])
def list_purchase_requests(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    department: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(PurchaseRequest).options(
        joinedload(PurchaseRequest.quotes),
        joinedload(PurchaseRequest.purchase_order),
        joinedload(PurchaseRequest.approvals),
        joinedload(PurchaseRequest.documents),
        joinedload(PurchaseRequest.workflow_executions),
    )
    if status_filter and status_filter != "ALL":
        q = q.filter(PurchaseRequest.status == status_filter)
    if department and department != "ALL":
        q = q.filter(PurchaseRequest.department == department)
    rows = q.order_by(PurchaseRequest.created_at.desc()).all()
    if search:
        s = search.strip().lower()
        rows = [
            r for r in rows
            if s in r.id.lower()
            or s in (r.title or "").lower()
            or s in (r.item_name or "").lower()
            or s in (r.requester_name or "").lower()
        ]
    return [_serialize_request(db, r) for r in rows]


@router.get("/requests/{request_id}", tags=["Purchase Requests"])
def get_purchase_request(request_id: str, db: Session = Depends(get_db)):
    pr = _load_request_or_404(db, request_id)
    return _serialize_request(db, pr)


@router.patch("/requests/{request_id}", tags=["Purchase Requests"])
def update_purchase_request(
    request_id: str,
    payload: PurchaseRequestUpdate,
    db: Session = Depends(get_db),
):
    pr = _load_request_or_404(db, request_id)
    if pr.status in {"PO_GENERATED", "APPROVED", "REJECTED"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot edit purchase request in terminal/approved state '{pr.status}'.",
        )
    update_data = payload.model_dump(exclude_unset=True)
    for k, v in update_data.items():
        setattr(pr, k, v)
    pr.updated_at = datetime.utcnow()
    db.commit()

    audit_service.log(
        db=db,
        request_id=pr.id,
        event_type="REQUEST_UPDATED",
        actor=pr.requester_name or "User",
        description=f"Updated purchase request fields: {', '.join(update_data.keys())}.",
        metadata={"updated_fields": list(update_data.keys())},
    )
    return _serialize_request(db, _load_request_or_404(db, pr.id))


@router.post("/documents/extract", tags=["Documents"])
async def extract_document_preview(
    file: UploadFile = File(...),
):
    """
    Upload a PDF, TXT, or DOCX document for extraction preview before submitting.
    User can review and correct extracted fields prior to workflow processing.
    """
    content = await file.read()
    safe_name, ext, size_bytes = document_service.validate_and_read(file, content)
    saved_path = document_service.save_file(safe_name, content)
    raw_text = document_service.extract_text(saved_path, ext)
    extraction = gemini_service.extract_purchase_request(raw_text)
    return {
        "file_name": safe_name,
        "file_type": ext,
        "file_size_bytes": size_bytes,
        "storage_path": saved_path,
        "extracted_text": raw_text,
        "extracted_fields": extraction["fields"],
        "missing_fields": extraction["missing_fields"],
        "extraction_source": extraction["extraction_source"],
    }


@router.post("/requests/{request_id}/documents", tags=["Documents"])
async def upload_request_document(
    request_id: str,
    file: UploadFile = File(...),
    apply_extracted: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    pr = _load_request_or_404(db, request_id)
    content = await file.read()
    safe_name, ext, size_bytes = document_service.validate_and_read(file, content)
    saved_path = document_service.save_file(safe_name, content)
    raw_text = document_service.extract_text(saved_path, ext)

    audit_service.log(
        db=db,
        request_id=pr.id,
        event_type="DOCUMENT_UPLOADED",
        actor=pr.requester_name or "User",
        description=f"Uploaded document '{safe_name}' ({ext}, {size_bytes} bytes).",
        metadata={"file_name": safe_name, "file_type": ext, "size_bytes": size_bytes},
    )

    extraction = gemini_service.extract_purchase_request(raw_text)
    fields = extraction["fields"]

    doc_row = RequestDocument(
        request_id=pr.id,
        file_name=safe_name,
        file_type=ext,
        file_size_bytes=size_bytes,
        storage_path=saved_path,
        extracted_text=raw_text,
        extracted_fields_json=fields,
        extraction_source=extraction["extraction_source"],
        raw_ai_response=extraction["raw_ai_response"],
    )
    db.add(doc_row)

    if apply_extracted:
        for field_name in ["title", "item_name", "description", "department", "business_justification", "requester_name", "priority"]:
            if fields.get(field_name) and not getattr(pr, field_name):
                setattr(pr, field_name, fields[field_name])
        if fields.get("quantity") and not pr.quantity:
            pr.quantity = int(fields["quantity"])
        if fields.get("estimated_unit_price") and not pr.estimated_unit_price:
            pr.estimated_unit_price = fields["estimated_unit_price"]
        if fields.get("total_budget") and not pr.total_budget:
            pr.total_budget = fields["total_budget"]
        if fields.get("required_delivery_date") and not pr.required_delivery_date:
            try:
                pr.required_delivery_date = date.fromisoformat(fields["required_delivery_date"])
            except ValueError:
                pass
        pr.missing_fields = extraction["missing_fields"]
        if fields.get("ai_summary"):
            pr.ai_analysis = fields["ai_summary"]

    db.commit()
    db.refresh(doc_row)

    audit_service.log(
        db=db,
        request_id=pr.id,
        event_type="AI_EXTRACTION_COMPLETED",
        actor=extraction["extraction_source"],
        description=(
            f"Extracted fields from '{safe_name}' via {extraction['extraction_source']}. "
            f"Missing fields detected: {extraction['missing_fields'] or 'None'}."
        ),
        metadata={"extraction_source": extraction["extraction_source"], "missing_fields": extraction["missing_fields"]},
    )

    return {
        "document": {
            "id": doc_row.id,
            "file_name": doc_row.file_name,
            "file_type": doc_row.file_type,
            "file_size_bytes": doc_row.file_size_bytes,
            "extraction_source": doc_row.extraction_source,
            "extracted_text": doc_row.extracted_text,
            "extracted_fields": fields,
            "missing_fields": extraction["missing_fields"],
        },
        "request": _serialize_request(db, _load_request_or_404(db, pr.id)),
    }


@router.post("/requests/{request_id}/process", tags=["Workflow"])
def process_purchase_request(request_id: str, db: Session = Depends(get_db)):
    pr = _load_request_or_404(db, request_id)
    updated = workflow_engine.process_request(db, pr, is_retry=False)
    return _serialize_request(db, _load_request_or_404(db, updated.id))


@router.post("/requests/{request_id}/retry", tags=["Workflow"])
def retry_purchase_request(request_id: str, db: Session = Depends(get_db)):
    pr = _load_request_or_404(db, request_id)
    if pr.status == "PO_GENERATED":
        # Safe idempotent return; never creates duplicate PO
        return _serialize_request(db, pr)

    audit_service.log(
        db=db,
        request_id=pr.id,
        event_type="RETRY_ATTEMPTED",
        actor="Operator",
        description=f"Manual workflow retry requested from state '{pr.status}'.",
        metadata={"previous_status": pr.status},
    )
    updated = workflow_engine.process_request(db, pr, is_retry=True)
    return _serialize_request(db, _load_request_or_404(db, updated.id))


@router.get("/requests/{request_id}/quotes", tags=["Vendors"])
def get_request_quotes(request_id: str, db: Session = Depends(get_db)):
    pr = _load_request_or_404(db, request_id)
    return _attach_vendor_names(db, pr.quotes)


@router.post("/requests/{request_id}/quotes/refresh", tags=["Vendors"])
def refresh_request_quotes(request_id: str, db: Session = Depends(get_db)):
    pr = _load_request_or_404(db, request_id)
    if pr.status in {"APPROVED", "PO_GENERATED", "REJECTED"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot refresh quotes when request is '{pr.status}'.",
        )
    policy_config = settings_service.get_policy_config(db)
    quotes, _, _ = vendor_service.fetch_and_score_quotes(db, pr, policy_config)
    return _attach_vendor_names(db, quotes)


@router.post("/requests/{request_id}/approval", tags=["Approvals"])
def submit_approval_decision(
    request_id: str,
    payload: ApprovalCreate,
    x_demo_role: Optional[str] = Header(default=None, alias="X-Demo-Role"),
    db: Session = Depends(get_db),
):
    pr = _load_request_or_404(db, request_id)
    updated_pr, approval = approval_service.decide(db, pr, payload, header_role=x_demo_role)
    return {
        "approval": ApprovalResponse.model_validate(approval),
        "request": _serialize_request(db, _load_request_or_404(db, updated_pr.id)),
    }


@router.get("/requests/{request_id}/audit", response_model=List[AuditLogResponse], tags=["Audit"])
def get_request_audit_logs(request_id: str, db: Session = Depends(get_db)):
    _load_request_or_404(db, request_id)
    return (
        db.query(AuditLog)
        .filter(AuditLog.request_id == request_id)
        .order_by(AuditLog.created_at.desc())
        .all()
    )


@router.get("/audit", response_model=List[AuditLogResponse], tags=["Audit"])
def list_all_audit_logs(
    event_type: Optional[str] = Query(default=None),
    request_id: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=200, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if event_type and event_type != "ALL":
        q = q.filter(AuditLog.event_type == event_type)
    if request_id:
        q = q.filter(AuditLog.request_id == request_id)
    rows = q.order_by(AuditLog.created_at.desc()).limit(limit).all()
    if search:
        s = search.strip().lower()
        rows = [
            r for r in rows
            if s in (r.description or "").lower()
            or s in (r.event_type or "").lower()
            or s in (r.actor or "").lower()
            or s in (r.request_id or "").lower()
        ]
    return rows


@router.get("/requests/{request_id}/purchase-order", response_model=PurchaseOrderResponse, tags=["Purchase Orders"])
def get_request_purchase_order(request_id: str, db: Session = Depends(get_db)):
    pr = _load_request_or_404(db, request_id)
    if not pr.purchase_order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No Purchase Order exists for this request. Purchase Orders are only generated after human approval.",
        )
    return pr.purchase_order


@router.get("/purchase-orders", response_model=List[PurchaseOrderResponse], tags=["Purchase Orders"])
def list_purchase_orders(db: Session = Depends(get_db)):
    return db.query(PurchaseOrder).order_by(PurchaseOrder.issued_at.desc()).all()


@router.get("/purchase-orders/{po_id}/pdf", tags=["Purchase Orders"])
def download_purchase_order_pdf(po_id: int, db: Session = Depends(get_db)):
    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id).first()
    if not po:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Purchase Order not found.")
    if not os.path.exists(po.pdf_path):
        pr = _load_request_or_404(db, po.request_id)
        vendor = db.query(Vendor).filter(Vendor.id == po.vendor_id).first()
        if vendor:
            po.pdf_path = po_service._draw_pdf(po, pr, vendor)
            db.commit()
    return FileResponse(
        path=po.pdf_path,
        media_type="application/pdf",
        filename=f"{po.po_number}.pdf",
    )


@router.get("/vendors", response_model=List[VendorBase], tags=["Vendors"])
def list_vendors(db: Session = Depends(get_db)):
    return vendor_service.ensure_default_vendors(db)


@router.patch("/vendors/{vendor_id}", response_model=VendorBase, tags=["Vendors"])
def update_vendor_status(vendor_id: int, payload: VendorStatusUpdate, db: Session = Depends(get_db)):
    vendor = db.query(Vendor).filter(Vendor.id == vendor_id).first()
    if not vendor:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vendor not found.")
    vendor.status = payload.status
    db.commit()
    db.refresh(vendor)
    audit_service.log(
        db=db,
        event_type="VENDOR_STATUS_UPDATED",
        actor="DemoControls",
        description=f"Vendor '{vendor.name}' status set to {vendor.status}.",
        metadata={"vendor_id": vendor.id, "status": vendor.status},
    )
    return vendor


@router.get("/dashboard/metrics", response_model=DashboardMetricsResponse, tags=["Dashboard"])
def get_dashboard_metrics(db: Session = Depends(get_db)):
    vendor_service.ensure_default_vendors(db)
    return metrics_service.get_dashboard_metrics(db)


@router.get("/settings", tags=["Settings"])
def get_policy_settings(db: Session = Depends(get_db)):
    return settings_service.get_policy_config(db)


@router.put("/settings", tags=["Settings"])
def update_policy_settings(payload: PolicySettingsPayload, db: Session = Depends(get_db)):
    updated = settings_service.update_policy_config(db, payload)
    audit_service.log(
        db=db,
        event_type="POLICY_SETTINGS_UPDATED",
        actor="Administrator",
        description="Updated procurement policy thresholds and demo controls.",
        metadata={"active_failure_simulation": updated.get("active_failure_simulation")},
    )
    return updated


@router.post("/demo/simulate", tags=["Demo Controls"])
def run_demo_simulation(payload: SimulationScenarioRequest, db: Session = Depends(get_db)):
    pr = seed_service.create_scenario_request(db, payload.scenario)
    return _serialize_request(db, _load_request_or_404(db, pr.id))


@router.post("/demo/seed", tags=["Demo Controls"])
def run_demo_seed(force: bool = Query(default=False), db: Session = Depends(get_db)):
    return seed_service.seed_all_hackathon_scenarios(db, force=force)
