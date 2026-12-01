import uuid
from datetime import datetime, date, timedelta
from decimal import Decimal
from sqlalchemy.orm import Session

from app.models.models import User, PurchaseRequest
from app.services.audit_service import audit_service
from app.services.vendor_service import vendor_service
from app.services.approval_service import approval_service
from app.schemas.schemas import ApprovalCreate
from app.workflow.engine import workflow_engine


DEFAULT_USERS = [
    {
        "email": "ananya.requester@procureflow.sim",
        "full_name": "Ananya Sharma",
        "role": "REQUESTER",
        "department": "Engineering",
    },
    {
        "email": "vikram.manager@procureflow.sim",
        "full_name": "Vikram Mehta",
        "role": "PROCUREMENT_MANAGER",
        "department": "Procurement",
    },
    {
        "email": "priya.admin@procureflow.sim",
        "full_name": "Priya Nair",
        "role": "ADMIN",
        "department": "Finance & Operations",
    },
]


class SeedService:
    @staticmethod
    def ensure_base_entities(db: Session) -> None:
        existing_emails = {u.email for u in db.query(User).all()}
        for u in DEFAULT_USERS:
            if u["email"] not in existing_emails:
                db.add(User(**u))
        db.commit()
        vendor_service.ensure_default_vendors(db)

    @staticmethod
    def create_scenario_request(db: Session, scenario: str) -> PurchaseRequest:
        SeedService.ensure_base_entities(db)
        sc = scenario.strip().upper()
        suffix = uuid.uuid4().hex[:4].upper()
        req_id = f"PR-2026-{suffix}"
        delivery = date.today() + timedelta(days=10)

        if sc == "NORMAL":
            pr = PurchaseRequest(
                id=req_id,
                title="Engineering Developer Laptops Refresh",
                item_name="Enterprise Developer Laptop 16-inch (32GB RAM, 1TB SSD)",
                description="Standardized engineering workstations for 5 new backend hires.",
                quantity=5,
                department="Engineering",
                estimated_unit_price=Decimal("68000.00"),
                total_budget=Decimal("400000.00"),
                required_delivery_date=delivery,
                business_justification="Onboarding 5 new platform engineers starting next sprint.",
                requester_name="Ananya Sharma",
                requester_email="ananya.requester@procureflow.sim",
                priority="HIGH",
                status="SUBMITTED",
                is_simulated_scenario=True,
                simulation_type=None,
            )
        elif sc == "BUDGET_EXCEEDED":
            pr = PurchaseRequest(
                id=req_id,
                title="IT Core Switch Cluster Upgrade",
                item_name="Enterprise 48-Port PoE+ Managed Network Switch",
                description="Redundant data center switching fabric upgrade.",
                quantity=8,
                department="IT",
                estimated_unit_price=Decimal("75000.00"),
                total_budget=Decimal("450000.00"),  # 8 * 75,000 = 600,000 > 450,000
                required_delivery_date=delivery,
                business_justification="Replacing end-of-life core switches in Server Room B.",
                requester_name="Rohan Verma",
                requester_email="rohan.it@procureflow.sim",
                priority="URGENT",
                status="SUBMITTED",
                is_simulated_scenario=True,
                simulation_type="BUDGET_EXCEEDED",
            )
        elif sc in {"MISSING_INFO", "INCOMPLETE_DATA"}:
            pr = PurchaseRequest(
                id=req_id,
                title="Marketing Conference Display Monitors",
                item_name="4K UltraSharp 32-inch Display",
                description="Monitors for upcoming product launch booth.",
                quantity=4,
                department="Marketing",
                estimated_unit_price=None,
                total_budget=None,
                required_delivery_date=delivery,
                business_justification="",
                requester_name="Sneha Kulkarni",
                requester_email="sneha.mkt@procureflow.sim",
                priority="MEDIUM",
                status="SUBMITTED",
                is_simulated_scenario=True,
                simulation_type="MISSING_INFO",
            )
        elif sc == "DUPLICATE":
            # Ensure at least one base request exists to duplicate against
            base = (
                db.query(PurchaseRequest)
                .filter(PurchaseRequest.department == "Engineering", PurchaseRequest.status != "REJECTED")
                .order_by(PurchaseRequest.created_at.asc())
                .first()
            )
            if not base:
                base = SeedService.create_scenario_request(db, "NORMAL")
            pr = PurchaseRequest(
                id=req_id,
                title=f"Duplicate: {base.title}",
                item_name=base.item_name,
                description=base.description,
                quantity=base.quantity,
                department=base.department,
                estimated_unit_price=base.estimated_unit_price,
                total_budget=base.total_budget,
                required_delivery_date=base.required_delivery_date,
                business_justification=base.business_justification,
                requester_name=base.requester_name,
                requester_email=base.requester_email,
                priority=base.priority,
                status="SUBMITTED",
                is_simulated_scenario=True,
                simulation_type="DUPLICATE",
            )
        elif sc == "TIMEOUT":
            pr = PurchaseRequest(
                id=req_id,
                title="Operations Warehouse Barcode Scanners",
                item_name="Industrial Wireless Barcode Scanner Kit",
                description="Ruggedized warehouse inventory scanning kits.",
                quantity=10,
                department="Operations",
                estimated_unit_price=Decimal("24000.00"),
                total_budget=Decimal("300000.00"),
                required_delivery_date=delivery,
                business_justification="Q4 warehouse throughput automation initiative.",
                requester_name="Karan Malhotra",
                requester_email="karan.ops@procureflow.sim",
                priority="HIGH",
                status="SUBMITTED",
                is_simulated_scenario=True,
                simulation_type="TIMEOUT",
            )
        elif sc == "INCOMPLETE_QUOTE":
            pr = PurchaseRequest(
                id=req_id,
                title="Facilities Conference Room Audio-Video Kit",
                item_name="4K Video Conferencing Bar & Mic Array",
                description="Boardroom conferencing hardware upgrade.",
                quantity=3,
                department="Facilities",
                estimated_unit_price=Decimal("65000.00"),
                total_budget=Decimal("250000.00"),
                required_delivery_date=delivery,
                business_justification="Hybrid executive meetings require clear AV coverage.",
                requester_name="Meera Iyer",
                requester_email="meera.fac@procureflow.sim",
                priority="MEDIUM",
                status="SUBMITTED",
                is_simulated_scenario=True,
                simulation_type="INCOMPLETE_QUOTE",
            )
        elif sc == "INACTIVE_VENDOR":
            pr = PurchaseRequest(
                id=req_id,
                title="Sales Team Ultrabook Procurement",
                item_name="Lightweight Business Ultrabook 14-inch",
                description="Field sales laptops with LTE connectivity.",
                quantity=4,
                department="Sales",
                estimated_unit_price=Decimal("66000.00"),
                total_budget=Decimal("320000.00"),
                required_delivery_date=delivery,
                business_justification="Field sales expansion across regional territories.",
                requester_name="Arjun Kapoor",
                requester_email="arjun.sales@procureflow.sim",
                priority="MEDIUM",
                status="SUBMITTED",
                is_simulated_scenario=True,
                simulation_type="INACTIVE_VENDOR",
            )
        elif sc == "SUSPICIOUS_QUOTE":
            pr = PurchaseRequest(
                id=req_id,
                title="HR Biometric Access Terminal Rollout",
                item_name="Enterprise Biometric Attendance & Access Terminal",
                description="Smartcard + biometric office entry terminals.",
                quantity=6,
                department="Human Resources",
                estimated_unit_price=Decimal("35000.00"),
                total_budget=Decimal("230000.00"),
                required_delivery_date=delivery,
                business_justification="Compliance upgrade for main office floor security.",
                requester_name="Divya Menon",
                requester_email="divya.hr@procureflow.sim",
                priority="HIGH",
                status="SUBMITTED",
                is_simulated_scenario=True,
                simulation_type="SUSPICIOUS_QUOTE",
            )
        else:
            pr = PurchaseRequest(
                id=req_id,
                title="General Office Workstations",
                item_name="Desktop Workstation Bundle",
                description="Standard office desktop bundle.",
                quantity=3,
                department="General",
                estimated_unit_price=Decimal("55000.00"),
                total_budget=Decimal("200000.00"),
                required_delivery_date=delivery,
                business_justification="Routine hardware replacement.",
                requester_name="Ananya Sharma",
                requester_email="ananya.requester@procureflow.sim",
                priority="MEDIUM",
                status="SUBMITTED",
                is_simulated_scenario=True,
                simulation_type=sc,
            )

        db.add(pr)
        db.commit()
        db.refresh(pr)

        audit_service.log(
            db=db,
            request_id=pr.id,
            event_type="REQUEST_SUBMITTED",
            actor=pr.requester_name or "DemoUser",
            description=f"Submitted simulated scenario '{sc}' request '{pr.title}'.",
            metadata={"scenario": sc, "department": pr.department},
        )
        return workflow_engine.process_request(db, pr)

    @staticmethod
    def seed_all_hackathon_scenarios(db: Session, force: bool = False) -> dict:
        SeedService.ensure_base_entities(db)
        existing_count = db.query(PurchaseRequest).count()
        if existing_count > 0 and not force:
            return {"seeded": False, "message": "Database already contains purchase requests.", "count": existing_count}

        # Scenario A: Normal procurement request -> Approved & PO Generated
        pr_a = SeedService.create_scenario_request(db, "NORMAL")
        if pr_a.status == "PENDING_APPROVAL":
            approval_service.decide(
                db=db,
                pr=pr_a,
                payload=ApprovalCreate(
                    approver_name="Priya Nair",
                    approver_role="ADMIN",
                    decision="APPROVED",
                    comments="Approved for Q4 engineering hiring plan. Recommended vendor offers fastest SLA.",
                ),
                header_role="ADMIN",
            )

        # Scenario B: Budget exceeded
        SeedService.create_scenario_request(db, "BUDGET_EXCEEDED")

        # Scenario C: Missing information
        SeedService.create_scenario_request(db, "MISSING_INFO")

        # Scenario D: Duplicate request (matches Scenario A)
        SeedService.create_scenario_request(db, "DUPLICATE")

        # Scenario E: Vendor API failure & safe recovery
        SeedService.create_scenario_request(db, "TIMEOUT")

        # Scenario F: Suspicious quotation
        SeedService.create_scenario_request(db, "SUSPICIOUS_QUOTE")

        return {
            "seeded": True,
            "message": "Seeded all 6 hackathon demonstration scenarios (A through F).",
            "count": db.query(PurchaseRequest).count(),
        }


seed_service = SeedService()
