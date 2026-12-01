from collections import defaultdict
from decimal import Decimal
from typing import Dict, Any, List
from sqlalchemy.orm import Session

from app.models.models import (
    PurchaseRequest,
    PurchaseOrder,
    VendorQuote,
    Vendor,
    Approval,
    AuditLog,
)
from app.services.settings_service import settings_service


class MetricsService:
    @staticmethod
    def get_dashboard_metrics(db: Session) -> Dict[str, Any]:
        requests = db.query(PurchaseRequest).order_by(PurchaseRequest.created_at.desc()).all()
        pos = db.query(PurchaseOrder).order_by(PurchaseOrder.issued_at.desc()).all()
        approvals = db.query(Approval).all()
        quotes = db.query(VendorQuote).all()
        vendors = {v.id: v for v in db.query(Vendor).all()}
        audit_logs = db.query(AuditLog).all()

        total_requests = len(requests)
        processing_states = {"SUBMITTED", "EXTRACTING", "VALIDATING", "DUPLICATE_CHECK", "POLICY_CHECK", "QUOTING"}
        processing_requests = sum(1 for r in requests if r.status in processing_states)
        pending_approvals = sum(1 for r in requests if r.status == "PENDING_APPROVAL")
        completed_pos = len(pos)

        suspicious_req_ids = {q.request_id for q in quotes if q.is_flagged_suspicious}
        exceptions_list = [
            r for r in requests
            if (r.policy_violations and len(r.policy_violations) > 0)
            or r.duplicate_detected
            or (r.missing_fields and len(r.missing_fields) > 0)
            or r.status in {"NEEDS_INFO", "FAILED"}
            or r.id in suspicious_req_ids
        ]
        exceptions_detected = len(exceptions_list)
        duplicates_prevented = sum(1 for r in requests if r.duplicate_detected)

        # Vendor failures recovered: requests that logged a VENDOR_FAILURE and recovered to PENDING_APPROVAL/APPROVED/PO_GENERATED
        vendor_failed_req_ids = {a.request_id for a in audit_logs if a.event_type == "VENDOR_FAILURE" and a.request_id}
        recovered_states = {"PENDING_APPROVAL", "APPROVED", "PO_GENERATED"}
        vendor_failures_recovered = sum(
            1 for r in requests if r.id in vendor_failed_req_ids and r.status in recovered_states
        )

        durations = [
            float(r.processing_duration_seconds)
            for r in requests
            if r.processing_duration_seconds is not None
        ]
        avg_proc_seconds = round(sum(durations) / len(durations), 2) if durations else 0.0

        policy_cfg = settings_service.get_policy_config(db)
        manual_baseline = float(policy_cfg.get("manual_processing_time_hours", 4.5))

        automated_completed_count = sum(
            1 for r in requests if r.status in {"PENDING_APPROVAL", "APPROVED", "PO_GENERATED", "REJECTED"}
        )
        total_auto_hours = sum(durations) / 3600.0 if durations else 0.0
        estimated_time_saved = round(
            max(0.0, (automated_completed_count * manual_baseline) - total_auto_hours), 2
        )

        success_count = sum(1 for r in requests if r.status in {"PENDING_APPROVAL", "APPROVED", "PO_GENERATED"})
        automation_success_rate = round((success_count / total_requests) * 100.0, 1) if total_requests > 0 else 0.0

        retry_events = sum(1 for a in audit_logs if a.event_type == "RETRY_ATTEMPTED")
        needs_info_count = sum(1 for r in requests if r.status == "NEEDS_INFO")
        manual_interventions_count = len(approvals) + needs_info_count + retry_events

        # Status distribution
        status_counts: Dict[str, int] = defaultdict(int)
        for r in requests:
            status_counts[r.status] += 1
        status_distribution = [
            {"status": k, "count": v}
            for k, v in sorted(status_counts.items(), key=lambda x: x[1], reverse=True)
        ]

        # Monthly spending (committed PO spend + estimated pipeline spend)
        monthly_map: Dict[str, Dict[str, float]] = defaultdict(lambda: {"committed_spend": 0.0, "pipeline_spend": 0.0})
        for po in pos:
            month_key = po.issued_at.strftime("%Y-%m") if po.issued_at else "Unknown"
            monthly_map[month_key]["committed_spend"] += float(Decimal(str(po.total_amount)))
        for r in requests:
            if r.status in {"PENDING_APPROVAL", "APPROVED"} and r.estimated_total_cost:
                month_key = r.created_at.strftime("%Y-%m") if r.created_at else "Unknown"
                monthly_map[month_key]["pipeline_spend"] += float(Decimal(str(r.estimated_total_cost)))
        monthly_spending = [
            {
                "month": m,
                "committed_spend": round(vals["committed_spend"], 2),
                "pipeline_spend": round(vals["pipeline_spend"], 2),
            }
            for m, vals in sorted(monthly_map.items())
        ]

        # Vendor comparison summary from real stored quotes
        vendor_stats: Dict[int, Dict[str, Any]] = {}
        for v_id, v in vendors.items():
            v_quotes = [q for q in quotes if q.vendor_id == v_id]
            avg_unit = round(sum(float(q.unit_price) for q in v_quotes) / len(v_quotes), 2) if v_quotes else float(v.standard_unit_price)
            avg_score = round(sum(float(q.total_score) for q in v_quotes) / len(v_quotes), 1) if v_quotes else 0.0
            rec_count = sum(1 for q in v_quotes if q.is_recommended)
            vendor_stats[v_id] = {
                "vendor_name": v.name,
                "status": v.status,
                "rating": float(v.rating),
                "delivery_days": int(v.standard_delivery_days),
                "avg_unit_price": avg_unit,
                "avg_score": avg_score,
                "quotes_count": len(v_quotes),
                "recommended_count": rec_count,
            }

        recent_activity = {
            "newly_submitted": [
                {
                    "id": r.id,
                    "title": r.title,
                    "department": r.department,
                    "status": r.status,
                    "estimated_total_cost": float(r.estimated_total_cost) if r.estimated_total_cost else None,
                    "created_at": r.created_at.isoformat(),
                }
                for r in requests[:5]
            ],
            "awaiting_approval": [
                {
                    "id": r.id,
                    "title": r.title,
                    "department": r.department,
                    "requester_name": r.requester_name,
                    "estimated_total_cost": float(r.estimated_total_cost) if r.estimated_total_cost else None,
                    "escalation_count": len(r.escalation_reasons or []),
                    "created_at": r.created_at.isoformat(),
                }
                for r in requests if r.status == "PENDING_APPROVAL"
            ][:5],
            "completed_pos": [
                {
                    "po_number": po.po_number,
                    "request_id": po.request_id,
                    "vendor_name": po.vendor_name,
                    "total_amount": float(po.total_amount),
                    "issued_at": po.issued_at.isoformat(),
                }
                for po in pos[:5]
            ],
            "recent_exceptions": [
                {
                    "id": r.id,
                    "title": r.title,
                    "status": r.status,
                    "reasons": (
                        (r.escalation_reasons or [])
                        or (r.policy_violations or [])
                        or ([f"Missing fields: {', '.join(r.missing_fields)}"] if r.missing_fields else [])
                    ),
                    "created_at": r.created_at.isoformat(),
                }
                for r in exceptions_list[:5]
            ],
        }

        return {
            "total_requests": total_requests,
            "processing_requests": processing_requests,
            "pending_approvals": pending_approvals,
            "completed_pos": completed_pos,
            "exceptions_detected": exceptions_detected,
            "duplicates_prevented": duplicates_prevented,
            "vendor_failures_recovered": vendor_failures_recovered,
            "human_approvals_count": len(approvals),
            "manual_interventions_count": manual_interventions_count,
            "average_processing_time_seconds": avg_proc_seconds,
            "manual_baseline_hours_per_request": manual_baseline,
            "estimated_time_saved_hours": estimated_time_saved,
            "automation_success_rate": automation_success_rate,
            "status_distribution": status_distribution,
            "monthly_spending": monthly_spending,
            "vendor_comparison_summary": list(vendor_stats.values()),
            "recent_activity": recent_activity,
        }


metrics_service = MetricsService()
