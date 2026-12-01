import re
from datetime import timedelta
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

from app.models.models import PurchaseRequest
from app.services.audit_service import audit_service


def _norm(text: Optional[str]) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text.strip().lower())


def _token_jaccard(a: str, b: str) -> float:
    tokens_a = set(re.findall(r"[a-z0-9]+", _norm(a)))
    tokens_b = set(re.findall(r"[a-z0-9]+", _norm(b)))
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


class DuplicateService:
    @staticmethod
    def check_duplicate(db: Session, pr: PurchaseRequest) -> Dict[str, Any]:
        """
        Deterministic duplicate detection based on requester, department,
        product name, quantity similarity, and date proximity.
        Never silently deletes requests; flags and logs every detection.
        """
        norm_requester = _norm(pr.requester_name)
        norm_dept = _norm(pr.department)
        norm_item = _norm(pr.item_name)
        qty = int(pr.quantity or 0)

        window_start = (pr.created_at or pr.updated_at) - timedelta(days=14) if (pr.created_at or pr.updated_at) else None

        candidates_q = db.query(PurchaseRequest).filter(
            PurchaseRequest.id != pr.id,
            PurchaseRequest.status.notin_(["REJECTED", "FAILED"]),
        )
        if window_start is not None:
            candidates_q = candidates_q.filter(PurchaseRequest.created_at >= window_start)

        candidates = candidates_q.order_by(PurchaseRequest.created_at.asc()).all()

        matched_pr: Optional[PurchaseRequest] = None
        match_reason = ""

        for cand in candidates:
            cand_req = _norm(cand.requester_name)
            cand_dept = _norm(cand.department)
            cand_item = _norm(cand.item_name)
            cand_qty = int(cand.quantity or 0)

            same_requester = norm_requester and norm_requester == cand_req
            same_dept = norm_dept and norm_dept == cand_dept

            # Quantity similarity within +/- 15%
            qty_close = False
            if qty > 0 and cand_qty > 0:
                diff_ratio = abs(qty - cand_qty) / max(qty, cand_qty)
                qty_close = diff_ratio <= 0.15

            # 1. Exact normalized match
            if same_requester and same_dept and norm_item and norm_item == cand_item and qty_close:
                matched_pr = cand
                match_reason = (
                    f"Exact normalized match with {cand.id} (same requester '{cand.requester_name}', "
                    f"department '{cand.department}', item '{cand.item_name}', quantity {cand_qty})."
                )
                break

            # 2. High token similarity on item name + same department + same requester/similar qty
            sim = _token_jaccard(norm_item, cand_item)
            if same_dept and sim >= 0.75 and qty_close and (same_requester or _token_jaccard(pr.title or "", cand.title or "") >= 0.75):
                matched_pr = cand
                match_reason = (
                    f"High similarity ({sim * 100:.0f}%) with {cand.id} in {cand.department} "
                    f"for '{cand.item_name}' (qty {cand_qty})."
                )
                break

        if matched_pr:
            pr.duplicate_detected = True
            pr.duplicate_of_id = matched_pr.id
            audit_service.log(
                db=db,
                request_id=pr.id,
                event_type="DUPLICATE_CHECK_COMPLETED",
                actor="DuplicateDetector",
                description=f"Duplicate detected: {match_reason}",
                metadata={
                    "duplicate_detected": True,
                    "duplicate_of_id": matched_pr.id,
                    "reason": match_reason,
                },
            )
            return {
                "duplicate_detected": True,
                "duplicate_of_id": matched_pr.id,
                "reason": match_reason,
            }

        pr.duplicate_detected = False
        pr.duplicate_of_id = None
        audit_service.log(
            db=db,
            request_id=pr.id,
            event_type="DUPLICATE_CHECK_COMPLETED",
            actor="DuplicateDetector",
            description="No duplicate purchase requests detected within the 14-day lookback window.",
            metadata={"duplicate_detected": False},
        )
        return {"duplicate_detected": False, "duplicate_of_id": None, "reason": None}


duplicate_service = DuplicateService()
