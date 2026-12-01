import time
import uuid
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.models import PurchaseRequest, Vendor, VendorQuote
from app.services.audit_service import audit_service


class VendorAPIError(Exception):
    """Simulated external vendor API failure."""


DEFAULT_VENDORS = [
    {
        "name": "Northstar Office Tech",
        "email": "quotes@northstartech.sim",
        "rating": Decimal("4.70"),
        "status": "ACTIVE",
        "standard_delivery_days": 5,
        "standard_unit_price": Decimal("68000.00"),
        "base_product": "Enterprise Workstation & Office Hardware",
    },
    {
        "name": "Metro Business Systems",
        "email": "sales@metrobusiness.sim",
        "rating": Decimal("4.40"),
        "status": "ACTIVE",
        "standard_delivery_days": 10,
        "standard_unit_price": Decimal("64500.00"),
        "base_product": "Commercial IT & Office Equipment",
    },
    {
        "name": "Brightline Supplies",
        "email": "orders@brightlinesupplies.sim",
        "rating": Decimal("4.80"),
        "status": "ACTIVE",
        "standard_delivery_days": 3,
        "standard_unit_price": Decimal("71000.00"),
        "base_product": "Priority Corporate Hardware & Supplies",
    },
]

# Deterministic pricing ratios relative to Northstar baseline (68,000)
VENDOR_PRICE_FACTORS = {
    "Northstar Office Tech": Decimal("1.0000"),
    "Metro Business Systems": Decimal("0.9485"),
    "Brightline Supplies": Decimal("1.0441"),
}


def _q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class VendorService:
    @staticmethod
    def ensure_default_vendors(db: Session) -> List[Vendor]:
        existing = {v.name: v for v in db.query(Vendor).all()}
        created = False
        for item in DEFAULT_VENDORS:
            if item["name"] not in existing:
                vendor = Vendor(**item)
                db.add(vendor)
                created = True
        if created:
            db.commit()
        return db.query(Vendor).order_by(Vendor.id.asc()).all()

    @staticmethod
    def _compute_unit_price(vendor: Vendor, estimated_unit_price: Decimal) -> Decimal:
        """
        Use exact canonical vendor prices (68,000 / 64,500 / 71,000) when the request's
        estimated unit price is in the standard workstation band (45,000 - 90,000 INR),
        and scale proportionally using each vendor's deterministic factor for other items.
        """
        if Decimal("45000.00") <= estimated_unit_price <= Decimal("90000.00"):
            return Decimal(str(vendor.standard_unit_price))
        factor = VENDOR_PRICE_FACTORS.get(vendor.name, Decimal("1.0000"))
        return _q2(estimated_unit_price * factor)

    @staticmethod
    def fetch_and_score_quotes(
        db: Session,
        pr: PurchaseRequest,
        policy_config: Dict[str, Any],
        simulate_timeout_once: bool = False,
    ) -> Tuple[List[VendorQuote], Optional[VendorQuote], List[str]]:
        """
        Simulates requesting quotations from all registered vendors with bounded retries,
        handles simulated failures (TIMEOUT, INCOMPLETE_QUOTE, INACTIVE_VENDOR, SUSPICIOUS_QUOTE),
        and deterministically scores & recommends the best compliant active vendor.
        """
        vendors = VendorService.ensure_default_vendors(db)
        sim_type = (pr.simulation_type or "").upper()
        max_retries = int(policy_config.get("max_vendor_retries", settings.MAX_VENDOR_RETRIES))
        retry_delay = float(settings.RETRY_DELAY_SECONDS)

        audit_service.log(
            db=db,
            request_id=pr.id,
            event_type="VENDOR_QUOTATION_REQUESTED",
            actor="VendorGateway",
            description=f"Requesting simulated quotations from {len(vendors)} vendors for '{pr.item_name}'.",
            metadata={"vendor_count": len(vendors), "simulation_type": sim_type or None},
        )

        # Simulated Vendor API Timeout with bounded retries
        should_timeout = sim_type in {"TIMEOUT", "TIMEOUT_FAIL"} or simulate_timeout_once
        if should_timeout:
            attempts = 0
            recovered = False
            last_error = "Simulated Vendor Gateway HTTP 504 Timeout after 5000ms"
            while attempts < max_retries:
                attempts += 1
                audit_service.log(
                    db=db,
                    request_id=pr.id,
                    event_type="VENDOR_FAILURE",
                    actor="VendorGateway",
                    description=f"Vendor API timeout on attempt {attempts}/{max_retries}: {last_error}",
                    metadata={"attempt": attempts, "max_retries": max_retries, "error": last_error},
                )
                if sim_type == "TIMEOUT" and attempts >= 1 and max_retries > 1:
                    # Bounded wait before retry
                    time.sleep(retry_delay)
                    audit_service.log(
                        db=db,
                        request_id=pr.id,
                        event_type="RETRY_ATTEMPTED",
                        actor="WorkflowEngine",
                        description=f"Retry #{attempts} to Vendor Gateway succeeded after transient timeout.",
                        metadata={"attempt": attempts, "recovered": True},
                    )
                    recovered = True
                    break
                if attempts < max_retries:
                    time.sleep(retry_delay)
                    audit_service.log(
                        db=db,
                        request_id=pr.id,
                        event_type="RETRY_ATTEMPTED",
                        actor="WorkflowEngine",
                        description=f"Retrying Vendor Gateway (attempt {attempts + 1}/{max_retries}).",
                        metadata={"attempt": attempts + 1, "recovered": False},
                    )
            if not recovered:
                raise VendorAPIError(
                    f"Vendor API timed out after {attempts} bounded retry attempts. Safe failure triggered."
                )

        # Remove any stale quotes from earlier unsuccessful attempts on this request before writing fresh quotes
        db.query(VendorQuote).filter(VendorQuote.request_id == pr.id).delete()
        db.flush()

        est_unit = Decimal(str(pr.estimated_unit_price or Decimal("68000.00")))
        qty = int(pr.quantity or 1)
        high_dev = Decimal(str(policy_config.get("suspicious_price_deviation_high", 0.50)))
        low_dev = Decimal(str(policy_config.get("suspicious_price_deviation_low", 0.60)))

        raw_quotes: List[Dict[str, Any]] = []
        warnings: List[str] = []

        for idx, vendor in enumerate(vendors):
            effective_status = vendor.status
            if sim_type == "INACTIVE_VENDOR" and vendor.name == "Metro Business Systems":
                effective_status = "INACTIVE"
                warnings.append(
                    f"Vendor '{vendor.name}' is marked INACTIVE and excluded from recommendation."
                )

            # Simulate incomplete quotation response from a vendor
            if sim_type == "INCOMPLETE_QUOTE" and vendor.name == "Brightline Supplies":
                audit_service.log(
                    db=db,
                    request_id=pr.id,
                    event_type="VENDOR_FAILURE",
                    actor="VendorGateway",
                    description=(
                        f"Vendor '{vendor.name}' returned incomplete quotation payload "
                        "(missing unit_price and delivery_days). Excluded from selection."
                    ),
                    metadata={"vendor_id": vendor.id, "vendor_name": vendor.name, "issue": "INCOMPLETE_PAYLOAD"},
                )
                warnings.append(
                    f"Incomplete quotation from '{vendor.name}' (missing unit price & delivery SLA) was rejected."
                )
                continue

            unit_price = VendorService._compute_unit_price(vendor, est_unit)
            delivery_days = int(vendor.standard_delivery_days)

            # Simulate suspiciously low/anomalous quote
            is_suspicious = False
            suspicion_reason = None
            if sim_type == "SUSPICIOUS_QUOTE" and vendor.name == "Metro Business Systems":
                unit_price = _q2(est_unit * Decimal("0.22"))  # 78% below estimate

            total_price = _q2(unit_price * Decimal(qty))

            # Deterministic suspicious price check
            if est_unit > Decimal("0"):
                ratio_diff = (unit_price - est_unit) / est_unit
                if ratio_diff > high_dev:
                    is_suspicious = True
                    pct = _q2(ratio_diff * Decimal("100"))
                    suspicion_reason = (
                        f"Quoted unit price is {pct}% above estimated unit price (threshold +{high_dev * 100:.0f}%)."
                    )
                elif ratio_diff < -low_dev:
                    is_suspicious = True
                    pct = _q2(abs(ratio_diff) * Decimal("100"))
                    suspicion_reason = (
                        f"Quoted unit price is {pct}% below estimated unit price (threshold -{low_dev * 100:.0f}%), "
                        "indicating potential counterfeit, bait pricing, or specification mismatch."
                    )

            if is_suspicious:
                warnings.append(f"Suspicious quotation flagged for {vendor.name}: {suspicion_reason}")
                audit_service.log(
                    db=db,
                    request_id=pr.id,
                    event_type="SUSPICIOUS_QUOTATION_FLAGGED",
                    actor="PolicyEngine",
                    description=f"Flagged suspicious quote from {vendor.name}: {suspicion_reason}",
                    metadata={
                        "vendor_name": vendor.name,
                        "quoted_unit_price": str(unit_price),
                        "estimated_unit_price": str(est_unit),
                    },
                )

            quote_ref = f"QT-{pr.id[-4:]}-{vendor.id}-{uuid.uuid4().hex[:4].upper()}"
            raw_quotes.append({
                "vendor": vendor,
                "quote_reference": quote_ref,
                "product_name": pr.item_name or vendor.base_product,
                "unit_price": unit_price,
                "total_price": total_price,
                "delivery_days": delivery_days,
                "vendor_rating": Decimal(str(vendor.rating)),
                "vendor_status": effective_status,
                "is_flagged_suspicious": is_suspicious,
                "suspicion_reason": suspicion_reason,
            })

        if not raw_quotes:
            raise VendorAPIError("No valid vendor quotations received.")

        eligible = [
            q for q in raw_quotes
            if q["vendor_status"] == "ACTIVE" and not q["is_flagged_suspicious"]
        ]
        # If all active quotes were flagged suspicious, still score active quotes for visibility but mark escalation
        scoring_pool = eligible if eligible else [q for q in raw_quotes if q["vendor_status"] == "ACTIVE"]

        min_price = min((q["total_price"] for q in scoring_pool), default=Decimal("1.00"))
        min_days = min((q["delivery_days"] for q in scoring_pool), default=1)

        saved_quotes: List[VendorQuote] = []
        for q in raw_quotes:
            if q["vendor_status"] != "ACTIVE":
                price_score = Decimal("0.00")
                delivery_score = Decimal("0.00")
                rating_score = Decimal("0.00")
                compliance_score = Decimal("0.00")
                total_score = Decimal("0.00")
                reason = "Excluded: Vendor status is INACTIVE."
            else:
                price_score = _q2((min_price / q["total_price"]) * Decimal("100")) if q["total_price"] > 0 else Decimal("0.00")
                delivery_score = _q2((Decimal(min_days) / Decimal(max(q["delivery_days"], 1))) * Decimal("100"))
                rating_score = _q2((q["vendor_rating"] / Decimal("5.00")) * Decimal("100"))
                compliance_score = Decimal("40.00") if q["is_flagged_suspicious"] else Decimal("100.00")

                # Transparent weighted score: 45% Price + 25% Delivery + 20% Rating + 10% Compliance
                total_score = _q2(
                    price_score * Decimal("0.45")
                    + delivery_score * Decimal("0.25")
                    + rating_score * Decimal("0.20")
                    + compliance_score * Decimal("0.10")
                )
                reason = (
                    f"Score {total_score}/100 (Price {price_score}×45% + Delivery {delivery_score}×25% "
                    f"+ Rating {rating_score}×20% + Compliance {compliance_score}×10%)."
                )

            quote_model = VendorQuote(
                request_id=pr.id,
                vendor_id=q["vendor"].id,
                quote_reference=q["quote_reference"],
                product_name=q["product_name"],
                unit_price=q["unit_price"],
                total_price=q["total_price"],
                delivery_days=q["delivery_days"],
                vendor_rating=q["vendor_rating"],
                vendor_status=q["vendor_status"],
                compliance_score=compliance_score,
                price_score=price_score,
                delivery_score=delivery_score,
                rating_score=rating_score,
                total_score=total_score,
                is_recommended=False,
                recommendation_reason=reason,
                is_flagged_suspicious=q["is_flagged_suspicious"],
                suspicion_reason=q["suspicion_reason"],
                quote_date=datetime.utcnow(),
            )
            db.add(quote_model)
            saved_quotes.append(quote_model)

        db.flush()

        # Select top-scoring ACTIVE quote (preferring non-suspicious quotes)
        active_non_suspicious = [
            q for q in saved_quotes if q.vendor_status == "ACTIVE" and not q.is_flagged_suspicious
        ]
        candidates = active_non_suspicious or [q for q in saved_quotes if q.vendor_status == "ACTIVE"]

        recommended_quote: Optional[VendorQuote] = None
        if candidates:
            recommended_quote = max(candidates, key=lambda item: Decimal(str(item.total_score)))
            recommended_quote.is_recommended = True
            vendor_obj = next((v for v in vendors if v.id == recommended_quote.vendor_id), None)
            v_name = vendor_obj.name if vendor_obj else f"Vendor #{recommended_quote.vendor_id}"
            recommended_quote.recommendation_reason = (
                f"RECOMMENDED ({recommended_quote.total_score}/100): Best overall balance of unit price "
                f"(INR {recommended_quote.unit_price:,.2f}), delivery speed ({recommended_quote.delivery_days} days), "
                f"and supplier rating ({recommended_quote.vendor_rating}/5.0) among compliant active vendors."
            )
            pr.recommended_vendor_id = recommended_quote.vendor_id

            audit_service.log(
                db=db,
                request_id=pr.id,
                event_type="VENDOR_QUOTATION_RECEIVED",
                actor="VendorScoringEngine",
                description=(
                    f"Received {len(saved_quotes)} vendor quotations. Recommended '{v_name}' "
                    f"(Score: {recommended_quote.total_score}/100, Total: INR {recommended_quote.total_price:,.2f})."
                ),
                metadata={
                    "quotes_count": len(saved_quotes),
                    "recommended_vendor": v_name,
                    "recommended_score": str(recommended_quote.total_score),
                    "recommended_total": str(recommended_quote.total_price),
                },
            )
        else:
            warnings.append("No active vendors available to recommend.")

        db.commit()
        for q in saved_quotes:
            db.refresh(q)

        return saved_quotes, recommended_quote, warnings


vendor_service = VendorService()
