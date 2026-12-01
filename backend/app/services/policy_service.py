from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Any, List, Tuple
from sqlalchemy.orm import Session

from app.models.models import PurchaseRequest
from app.services.audit_service import audit_service


def _q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class PolicyService:
    @staticmethod
    def validate_fields(pr: PurchaseRequest) -> Tuple[bool, List[str]]:
        """
        Deterministically validate mandatory procurement request fields.
        AI is never allowed to silently invent missing financial information.
        """
        missing: List[str] = []

        if not pr.title or len(pr.title.strip()) < 2:
            missing.append("title")
        if not pr.item_name or not pr.item_name.strip():
            missing.append("item_name")
        if pr.quantity is None or int(pr.quantity) <= 0:
            missing.append("quantity (must be > 0)")
        if not pr.department or not pr.department.strip():
            missing.append("department")
        if pr.estimated_unit_price is None or Decimal(str(pr.estimated_unit_price)) <= Decimal("0.00"):
            missing.append("estimated_unit_price (must be > 0)")
        if pr.total_budget is None or Decimal(str(pr.total_budget)) <= Decimal("0.00"):
            missing.append("total_budget (must be > 0)")
        if not pr.requester_name or not pr.requester_name.strip():
            missing.append("requester_name")
        if (pr.simulation_type or "").upper() == "MISSING_INFO" and (
            not pr.business_justification or not pr.business_justification.strip()
        ):
            missing.append("business_justification")

        return len(missing) == 0, missing

    @staticmethod
    def evaluate_policies(
        db: Session,
        pr: PurchaseRequest,
        policy_config: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Deterministic Python policy engine using Decimal arithmetic exclusively.
        Never uses floating-point math for financial decisions.
        """
        violations: List[str] = []
        warnings: List[str] = []
        escalations: List[str] = []

        qty = Decimal(int(pr.quantity or 0))
        unit_price = Decimal(str(pr.estimated_unit_price or Decimal("0.00")))
        total_budget = Decimal(str(pr.total_budget or Decimal("0.00")))
        estimated_total = _q2(qty * unit_price)
        pr.estimated_total_cost = estimated_total

        if qty <= Decimal("0"):
            violations.append("Quantity must be greater than zero.")
        if unit_price <= Decimal("0.00"):
            violations.append("Estimated unit price must be positive.")

        # Request budget check
        if estimated_total > total_budget:
            msg = (
                f"Budget Exceeded: Estimated total cost (INR {estimated_total:,.2f}) exceeds "
                f"request budget (INR {total_budget:,.2f})."
            )
            violations.append(msg)
            escalations.append(msg)

        # Department budget check
        dept_budgets = policy_config.get("department_budgets", {})
        dept_name = pr.department or "General"
        dept_limit_raw = dept_budgets.get(dept_name, dept_budgets.get("General", 300000.0))
        dept_limit = Decimal(str(dept_limit_raw))

        if estimated_total > dept_limit:
            msg = (
                f"Department Budget Cap Exceeded: Estimated total (INR {estimated_total:,.2f}) exceeds "
                f"{dept_name} department single-request cap (INR {dept_limit:,.2f})."
            )
            violations.append(msg)
            escalations.append(msg)

        # Approval tier thresholds
        mgr_threshold = Decimal(str(policy_config.get("approval_threshold_manager", 50000.0)))
        admin_threshold = Decimal(str(policy_config.get("approval_threshold_admin", 200000.0)))

        required_role = "PROCUREMENT_MANAGER"
        if estimated_total > admin_threshold:
            required_role = "ADMIN"
            escalations.append(
                f"High-Value Escalation: Total (INR {estimated_total:,.2f}) exceeds Admin threshold "
                f"(INR {admin_threshold:,.2f}); Administrator approval required."
            )
        elif estimated_total > mgr_threshold:
            warnings.append(
                f"Total (INR {estimated_total:,.2f}) exceeds Manager threshold (INR {mgr_threshold:,.2f}); "
                "Procurement Manager approval required."
            )

        if not pr.business_justification or not pr.business_justification.strip():
            warnings.append("Business justification is empty; reviewer verification recommended.")

        if pr.duplicate_detected:
            dup_msg = (
                f"Duplicate Request Detected: Matches existing request {pr.duplicate_of_id}. "
                "Human review required before any PO can be issued."
            )
            violations.append(dup_msg)
            escalations.append(dup_msg)

        # Human approval is always mandatory before PO generation
        pr.policy_violations = violations
        pr.policy_warnings = warnings
        pr.escalation_reasons = escalations

        audit_service.log(
            db=db,
            request_id=pr.id,
            event_type="POLICY_CHECK_COMPLETED",
            actor="PolicyEngine",
            description=(
                f"Policy evaluation completed: {len(violations)} violation(s), {len(warnings)} warning(s). "
                f"Estimated total INR {estimated_total:,.2f}."
            ),
            metadata={
                "estimated_total_cost": str(estimated_total),
                "total_budget": str(total_budget),
                "department_limit": str(dept_limit),
                "required_approval_role": required_role,
                "violations": violations,
                "warnings": warnings,
            },
        )

        return {
            "passed": len(violations) == 0,
            "estimated_total_cost": estimated_total,
            "required_approval_role": required_role,
            "violations": violations,
            "warnings": warnings,
            "escalations": escalations,
        }


policy_service = PolicyService()
