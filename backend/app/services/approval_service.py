from datetime import datetime
from decimal import Decimal
from typing import Tuple
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import require_approver_role, normalize_role
from app.models.models import PurchaseRequest, Approval, PurchaseOrder
from app.schemas.schemas import ApprovalCreate
from app.services.audit_service import audit_service
from app.services.po_service import po_service
from app.services.settings_service import settings_service
from app.workflow.engine import WorkflowEngine


class ApprovalService:
    @staticmethod
    def decide(
        db: Session,
        pr: PurchaseRequest,
        payload: ApprovalCreate,
        header_role: str = None,
    ) -> Tuple[PurchaseRequest, Approval]:
        # Backend authorization enforcement (AI can NEVER approve)
        effective_role = require_approver_role(header_role=header_role, body_role=payload.approver_role)

        if pr.status == "PO_GENERATED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Purchase Order has already been generated for this request.",
            )

        if pr.status != "PENDING_APPROVAL":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Request must be in PENDING_APPROVAL state before decision (current state: '{pr.status}').",
            )

        decision = payload.decision.upper()
        comments = (payload.comments or "").strip()

        if decision in {"REJECTED", "NEEDS_INFO"} and len(comments) < 3:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A written reason is required when rejecting or requesting more information.",
            )

        if decision == "APPROVED":
            # High-value escalation enforcement: above admin threshold requires ADMIN
            policy_config = settings_service.get_policy_config(db)
            admin_threshold = Decimal(str(policy_config.get("approval_threshold_admin", 200000.0)))
            est_total = Decimal(str(pr.estimated_total_cost or 0))
            if est_total > admin_threshold and effective_role != "ADMIN":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=(
                        f"Request total (INR {est_total:,.2f}) exceeds Admin threshold (INR {admin_threshold:,.2f}). "
                        "Administrator role is required to approve."
                    ),
                )

            # Duplicate PO prevention
            if pr.duplicate_detected and pr.duplicate_of_id:
                orig_po = db.query(PurchaseOrder).filter(PurchaseOrder.request_id == pr.duplicate_of_id).first()
                if orig_po:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=(
                            f"Duplicate request blocked from PO generation: Original request {pr.duplicate_of_id} "
                            f"already generated Purchase Order {orig_po.po_number}."
                        ),
                    )

        approval = Approval(
            request_id=pr.id,
            approver_name=payload.approver_name,
            approver_role=effective_role,
            decision=decision,
            comments=comments,
            decided_at=datetime.utcnow(),
        )
        db.add(approval)
        db.flush()

        if decision == "APPROVED":
            WorkflowEngine.transition(db, pr, "APPROVED", actor=payload.approver_name)
            audit_service.log(
                db=db,
                request_id=pr.id,
                event_type="APPROVAL_DECISION",
                actor=f"{payload.approver_name} ({effective_role})",
                description=f"Request APPROVED by {payload.approver_name} ({effective_role}). Notes: {comments}",
                metadata={"decision": "APPROVED", "role": effective_role, "comments": comments},
            )
            # Generate PO + PDF deterministically after approval
            po_service.generate_po_for_approved_request(db, pr, payload.approver_name)

        elif decision == "REJECTED":
            WorkflowEngine.transition(db, pr, "REJECTED", actor=payload.approver_name)
            audit_service.log(
                db=db,
                request_id=pr.id,
                event_type="APPROVAL_DECISION",
                actor=f"{payload.approver_name} ({effective_role})",
                description=f"Request REJECTED by {payload.approver_name} ({effective_role}). Reason: {comments}",
                metadata={"decision": "REJECTED", "role": effective_role, "comments": comments},
            )
            db.commit()

        elif decision == "NEEDS_INFO":
            WorkflowEngine.transition(db, pr, "NEEDS_INFO", actor=payload.approver_name)
            esc = list(pr.escalation_reasons or [])
            esc.append(f"Approver requested more information: {comments}")
            pr.escalation_reasons = esc
            audit_service.log(
                db=db,
                request_id=pr.id,
                event_type="APPROVAL_DECISION",
                actor=f"{payload.approver_name} ({effective_role})",
                description=f"Approver requested more info ({payload.approver_name}): {comments}",
                metadata={"decision": "NEEDS_INFO", "role": effective_role, "comments": comments},
            )
            db.commit()

        db.refresh(pr)
        db.refresh(approval)
        return pr, approval


approval_service = ApprovalService()
