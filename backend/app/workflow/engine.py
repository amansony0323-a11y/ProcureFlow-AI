import uuid
from datetime import datetime
from decimal import Decimal
from typing import Dict, Set, Any
from sqlalchemy.orm import Session

from app.models.models import PurchaseRequest, WorkflowExecution, PurchaseOrder
from app.services.audit_service import audit_service
from app.services.policy_service import policy_service
from app.services.duplicate_service import duplicate_service
from app.services.vendor_service import vendor_service, VendorAPIError
from app.services.settings_service import settings_service


# Explicit state machine transition table covering all 12 procurement states
VALID_TRANSITIONS: Dict[str, Set[str]] = {
    "SUBMITTED": {"EXTRACTING", "VALIDATING", "NEEDS_INFO", "FAILED"},
    "EXTRACTING": {"VALIDATING", "NEEDS_INFO", "FAILED"},
    "NEEDS_INFO": {"VALIDATING", "EXTRACTING", "SUBMITTED", "REJECTED", "FAILED"},
    "VALIDATING": {"NEEDS_INFO", "DUPLICATE_CHECK", "FAILED"},
    "DUPLICATE_CHECK": {"POLICY_CHECK", "PENDING_APPROVAL", "FAILED"},
    "POLICY_CHECK": {"QUOTING", "PENDING_APPROVAL", "FAILED"},
    "QUOTING": {"PENDING_APPROVAL", "FAILED"},
    "PENDING_APPROVAL": {"APPROVED", "REJECTED", "NEEDS_INFO", "FAILED"},
    "APPROVED": {"PO_GENERATED", "FAILED"},
    "REJECTED": set(),
    "PO_GENERATED": set(),
    "FAILED": {"QUOTING", "VALIDATING", "POLICY_CHECK", "DUPLICATE_CHECK", "PENDING_APPROVAL"},
}


class InvalidStateTransitionError(Exception):
    pass


class WorkflowEngine:
    @staticmethod
    def transition(db: Session, pr: PurchaseRequest, target_state: str, actor: str = "WorkflowEngine") -> None:
        current = pr.status
        if current == target_state:
            return
        allowed = VALID_TRANSITIONS.get(current, set())
        if target_state not in allowed:
            raise InvalidStateTransitionError(
                f"Invalid workflow state transition from '{current}' to '{target_state}'."
            )
        pr.status = target_state
        pr.updated_at = datetime.utcnow()
        db.flush()

    @staticmethod
    def _record_step(
        db: Session,
        pr: PurchaseRequest,
        step: str,
        step_status: str,
        error_message: str = None,
        retry_count: int = 0,
        max_retries: int = 3,
    ) -> WorkflowExecution:
        key = f"{pr.id}:{step}:{uuid.uuid4().hex[:8]}"
        exec_row = WorkflowExecution(
            request_id=pr.id,
            current_step=step,
            step_status=step_status,
            error_message=error_message,
            retry_count=retry_count,
            max_retries=max_retries,
            idempotency_key=key,
            executed_at=datetime.utcnow(),
        )
        db.add(exec_row)
        db.flush()
        return exec_row

    @staticmethod
    def process_request(db: Session, pr: PurchaseRequest, is_retry: bool = False) -> PurchaseRequest:
        """
        Executes the deterministic procurement workflow from validation through
        duplicate check, policy check, vendor quotation & scoring, up to PENDING_APPROVAL.
        Idempotent and safe against duplicate PO generation or repeated execution.
        """
        # Irreversible terminal guard
        existing_po = db.query(PurchaseOrder).filter(PurchaseOrder.request_id == pr.id).first()
        if pr.status == "PO_GENERATED" or existing_po is not None:
            audit_service.log(
                db=db,
                request_id=pr.id,
                event_type="IDEMPOTENCY_GUARD_TRIGGERED",
                actor="WorkflowEngine",
                description="Purchase Order already generated for this request. Skipping re-execution.",
                metadata={"po_number": existing_po.po_number if existing_po else None},
            )
            return pr

        if not is_retry and pr.status in {"PENDING_APPROVAL", "APPROVED", "REJECTED"}:
            return pr

        policy_config = settings_service.get_policy_config(db)

        if not pr.workflow_started_at:
            pr.workflow_started_at = datetime.utcnow()

        try:
            # Determine starting point safely (preserve prior successful steps on retry)
            resuming_quoting = is_retry and pr.status == "FAILED" and any(
                we.current_step == "POLICY_CHECK" and we.step_status == "SUCCESS"
                for we in pr.workflow_executions
            )

            if not resuming_quoting:
                # STEP 1-3: Validate required fields
                WorkflowEngine.transition(db, pr, "VALIDATING")
                is_valid, missing = policy_service.validate_fields(pr)
                pr.missing_fields = missing

                if not is_valid:
                    WorkflowEngine._record_step(
                        db, pr, "VALIDATING", "FAILED",
                        error_message=f"Missing mandatory fields: {', '.join(missing)}",
                    )
                    WorkflowEngine.transition(db, pr, "NEEDS_INFO")
                    pr.escalation_reasons = [f"Missing mandatory information: {', '.join(missing)}"]
                    audit_service.log(
                        db=db,
                        request_id=pr.id,
                        event_type="VALIDATION_FAILED",
                        actor="ValidationEngine",
                        description=f"Request paused in NEEDS_INFO due to missing fields: {', '.join(missing)}",
                        metadata={"missing_fields": missing},
                    )
                    db.commit()
                    db.refresh(pr)
                    return pr

                WorkflowEngine._record_step(db, pr, "VALIDATING", "SUCCESS")
                audit_service.log(
                    db=db,
                    request_id=pr.id,
                    event_type="VALIDATION_COMPLETED",
                    actor="ValidationEngine",
                    description="All mandatory fields validated successfully.",
                    metadata={"quantity": pr.quantity, "department": pr.department},
                )

                # STEP 4: Duplicate detection
                WorkflowEngine.transition(db, pr, "DUPLICATE_CHECK")
                dup_result = duplicate_service.check_duplicate(db, pr)
                WorkflowEngine._record_step(db, pr, "DUPLICATE_CHECK", "SUCCESS")

                # STEP 5: Policy & Budget check
                WorkflowEngine.transition(db, pr, "POLICY_CHECK")
                policy_result = policy_service.evaluate_policies(db, pr, policy_config)
                WorkflowEngine._record_step(db, pr, "POLICY_CHECK", "SUCCESS")

                # If duplicate_action is BLOCK and duplicate found, escalate directly without generating quotes
                dup_action = str(policy_config.get("duplicate_action", "FLAG")).upper()
                if dup_result["duplicate_detected"] and (dup_action == "BLOCK" or (pr.simulation_type or "").upper() == "DUPLICATE"):
                    WorkflowEngine.transition(db, pr, "PENDING_APPROVAL")
                    pr.workflow_completed_at = datetime.utcnow()
                    pr.processing_duration_seconds = Decimal(
                        str(round((pr.workflow_completed_at - pr.workflow_started_at).total_seconds(), 3))
                    )
                    audit_service.log(
                        db=db,
                        request_id=pr.id,
                        event_type="APPROVAL_REQUESTED",
                        actor="WorkflowEngine",
                        description=(
                            f"Duplicate request flagged & escalated to human approval ({dup_result['duplicate_of_id']}). "
                            "Vendor quoting skipped to prevent duplicate procurement."
                        ),
                        metadata={"duplicate_of_id": dup_result["duplicate_of_id"]},
                    )
                    db.commit()
                    db.refresh(pr)
                    return pr

            # STEP 6-8: Request & score simulated vendor quotations
            WorkflowEngine.transition(db, pr, "QUOTING")
            try:
                # If retrying from FAILED after a persistent timeout simulation, clear transient failure flag
                if is_retry and (pr.simulation_type or "").upper() == "TIMEOUT_FAIL":
                    pr.simulation_type = "TIMEOUT"

                quotes, recommended, quote_warnings = vendor_service.fetch_and_score_quotes(
                    db=db,
                    pr=pr,
                    policy_config=policy_config,
                )
                if quote_warnings:
                    existing_warnings = list(pr.policy_warnings or [])
                    for w in quote_warnings:
                        if w not in existing_warnings:
                            existing_warnings.append(w)
                    pr.policy_warnings = existing_warnings
                    if any("Suspicious" in w for w in quote_warnings):
                        esc = list(pr.escalation_reasons or [])
                        for w in quote_warnings:
                            if "Suspicious" in w and w not in esc:
                                esc.append(w)
                        pr.escalation_reasons = esc

                WorkflowEngine._record_step(db, pr, "QUOTING", "SUCCESS")
            except VendorAPIError as exc:
                WorkflowEngine._record_step(
                    db,
                    pr,
                    "QUOTING",
                    "FAILED",
                    error_message=str(exc),
                    retry_count=int(policy_config.get("max_vendor_retries", 3)),
                    max_retries=int(policy_config.get("max_vendor_retries", 3)),
                )
                WorkflowEngine.transition(db, pr, "FAILED")
                esc = list(pr.escalation_reasons or [])
                esc.append(str(exc))
                pr.escalation_reasons = esc
                audit_service.log(
                    db=db,
                    request_id=pr.id,
                    event_type="WORKFLOW_FAILURE",
                    actor="WorkflowEngine",
                    description=f"Workflow entered safe FAILED state at QUOTING: {exc}",
                    metadata={"step": "QUOTING", "error": str(exc)},
                )
                db.commit()
                db.refresh(pr)
                return pr

            # STEP 9: Route to human approval
            WorkflowEngine.transition(db, pr, "PENDING_APPROVAL")
            pr.workflow_completed_at = datetime.utcnow()
            pr.processing_duration_seconds = Decimal(
                str(round(max(0.01, (pr.workflow_completed_at - pr.workflow_started_at).total_seconds()), 3))
            )

            # Build clear deterministic summary if ai_analysis isn't already populated
            if not pr.ai_analysis:
                rec_summary = recommended.recommendation_reason if recommended else "No vendor recommended."
                violations_txt = "; ".join(pr.policy_violations or []) or "None"
                pr.ai_analysis = (
                    f"Automated Evaluation Summary: Estimated total INR {Decimal(str(pr.estimated_total_cost or 0)):,.2f}. "
                    f"Policy violations: {violations_txt}. {rec_summary}"
                )

            audit_service.log(
                db=db,
                request_id=pr.id,
                event_type="APPROVAL_REQUESTED",
                actor="WorkflowEngine",
                description=(
                    f"Request routed to human Approval Inbox (Escalations: {len(pr.escalation_reasons or [])})."
                ),
                metadata={
                    "recommended_vendor_id": pr.recommended_vendor_id,
                    "escalation_reasons": pr.escalation_reasons or [],
                },
            )
            db.commit()
            db.refresh(pr)
            return pr

        except Exception as exc:
            db.rollback()
            pr_obj = db.query(PurchaseRequest).filter(PurchaseRequest.id == pr.id).first()
            if pr_obj:
                pr_obj.status = "FAILED"
                audit_service.log(
                    db=db,
                    request_id=pr_obj.id,
                    event_type="WORKFLOW_FAILURE",
                    actor="WorkflowEngine",
                    description=f"Unexpected workflow failure: {exc}",
                    metadata={"error": str(exc)},
                )
                db.commit()
                db.refresh(pr_obj)
                return pr_obj
            raise


workflow_engine = WorkflowEngine()
