import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from sqlalchemy.orm import Session
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from app.core.config import settings
from app.models.models import PurchaseRequest, PurchaseOrder, VendorQuote, Vendor
from app.services.audit_service import audit_service


class POGenerationError(Exception):
    pass


class POService:
    @staticmethod
    def _draw_pdf(po: PurchaseOrder, pr: PurchaseRequest, vendor: Vendor) -> str:
        os.makedirs(settings.PO_DIR, exist_ok=True)
        pdf_path = str(Path(settings.PO_DIR) / f"{po.po_number}.pdf")

        c = canvas.Canvas(pdf_path, pagesize=A4)
        width, height = A4

        # Diagonal simulation watermark
        c.saveState()
        c.translate(width / 2, height / 2)
        c.rotate(38)
        c.setFillColor(colors.Color(0.88, 0.90, 0.94, alpha=0.55))
        c.setFont("Helvetica-Bold", 26)
        c.drawCentredString(0, 0, "SIMULATED - NOT A REAL PURCHASE ORDER")
        c.restoreState()

        # Header banner
        c.setFillColor(colors.HexColor("#0f172a"))
        c.rect(0, height - 34 * mm, width, 34 * mm, fill=True, stroke=False)

        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 20)
        c.drawString(18 * mm, height - 16 * mm, "ProcureFlow AI")
        c.setFont("Helvetica", 10)
        c.drawString(18 * mm, height - 22 * mm, "Autonomous Procurement Automation Platform")

        c.setFont("Helvetica-Bold", 15)
        c.drawRightString(width - 18 * mm, height - 16 * mm, "PURCHASE ORDER")
        c.setFont("Helvetica", 10)
        c.drawRightString(width - 18 * mm, height - 22 * mm, f"PO #: {po.po_number}")

        # Prominent simulation disclaimer bar
        c.setFillColor(colors.HexColor("#fef3c7"))
        c.rect(18 * mm, height - 45 * mm, width - 36 * mm, 8 * mm, fill=True, stroke=False)
        c.setFillColor(colors.HexColor("#92400e"))
        c.setFont("Helvetica-Bold", 9)
        c.drawCentredString(width / 2, height - 42.3 * mm, "SIMULATED - NOT A REAL PURCHASE ORDER (HACKATHON DEMO)")

        # Metadata columns
        y = height - 56 * mm
        c.setFillColor(colors.HexColor("#0f172a"))
        c.setFont("Helvetica-Bold", 10)
        c.drawString(18 * mm, y, "PURCHASE ORDER DETAILS")
        c.drawString(110 * mm, y, "VENDOR INFORMATION")

        c.setStrokeColor(colors.HexColor("#cbd5e1"))
        c.line(18 * mm, y - 2 * mm, width - 18 * mm, y - 2 * mm)

        y -= 8 * mm
        c.setFont("Helvetica", 9.5)
        c.setFillColor(colors.HexColor("#334155"))
        left_lines = [
            f"PO Number: {po.po_number}",
            f"Request Reference: {pr.id}",
            f"Issued Date: {po.issued_at.strftime('%Y-%m-%d %H:%M UTC')}",
            f"Department: {pr.department}",
            f"Requester: {pr.requester_name}",
            f"Approval Status: APPROVED",
            f"Authorized Approver: {po.approver_name}",
        ]
        right_lines = [
            f"Vendor Name: {vendor.name}",
            f"Vendor Email: {vendor.email}",
            f"Vendor Rating: {vendor.rating} / 5.0",
            f"Vendor Status: {vendor.status}",
            f"Estimated Delivery: {po.delivery_estimate_days} business days",
            f"Priority: {pr.priority}",
        ]
        for idx, line in enumerate(left_lines):
            c.drawString(18 * mm, y - idx * 5.5 * mm, line)
        for idx, line in enumerate(right_lines):
            c.drawString(110 * mm, y - idx * 5.5 * mm, line)

        # Line items table
        table_top = y - 48 * mm
        c.setFillColor(colors.HexColor("#1e3a8a"))
        c.rect(18 * mm, table_top, width - 36 * mm, 9 * mm, fill=True, stroke=False)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 9)
        c.drawString(21 * mm, table_top + 3 * mm, "Item / Description")
        c.drawRightString(118 * mm, table_top + 3 * mm, "Qty")
        c.drawRightString(152 * mm, table_top + 3 * mm, "Unit Price (INR)")
        c.drawRightString(width - 21 * mm, table_top + 3 * mm, "Total (INR)")

        row_y = table_top - 10 * mm
        c.setFillColor(colors.HexColor("#f8fafc"))
        c.rect(18 * mm, row_y, width - 36 * mm, 12 * mm, fill=True, stroke=True)
        c.setFillColor(colors.HexColor("#0f172a"))
        c.setFont("Helvetica", 9.5)
        item_label = (po.item_name or "Requested Item")[:46]
        c.drawString(21 * mm, row_y + 4.5 * mm, item_label)
        c.drawRightString(118 * mm, row_y + 4.5 * mm, str(po.quantity))
        c.drawRightString(152 * mm, row_y + 4.5 * mm, f"INR {Decimal(str(po.unit_price)):,.2f}")
        c.setFont("Helvetica-Bold", 9.5)
        c.drawRightString(width - 21 * mm, row_y + 4.5 * mm, f"INR {Decimal(str(po.total_amount)):,.2f}")

        # Total Box
        total_y = row_y - 16 * mm
        c.setFillColor(colors.HexColor("#eff6ff"))
        c.rect(115 * mm, total_y, width - 133 * mm, 11 * mm, fill=True, stroke=True)
        c.setFillColor(colors.HexColor("#1e3a8a"))
        c.setFont("Helvetica-Bold", 11)
        c.drawString(119 * mm, total_y + 3.5 * mm, "GRAND TOTAL:")
        c.drawRightString(width - 21 * mm, total_y + 3.5 * mm, f"INR {Decimal(str(po.total_amount)):,.2f}")

        # Terms and Conditions
        terms_y = total_y - 18 * mm
        c.setFillColor(colors.HexColor("#0f172a"))
        c.setFont("Helvetica-Bold", 10)
        c.drawString(18 * mm, terms_y, "TERMS & CONDITIONS")
        c.setFont("Helvetica", 8.5)
        c.setFillColor(colors.HexColor("#475569"))
        terms_lines = po.terms_and_conditions.split("\n")
        for idx, line in enumerate(terms_lines[:6]):
            c.drawString(18 * mm, terms_y - (idx + 1) * 5 * mm, line[:105])

        # Footer
        c.setStrokeColor(colors.HexColor("#cbd5e1"))
        c.line(18 * mm, 22 * mm, width - 18 * mm, 22 * mm)
        c.setFont("Helvetica", 8)
        c.setFillColor(colors.HexColor("#64748b"))
        c.drawString(18 * mm, 16 * mm, "Generated deterministically by ProcureFlow AI after authorized human approval.")
        c.drawRightString(width - 18 * mm, 16 * mm, "SIMULATED - NOT A REAL PURCHASE ORDER")

        c.showPage()
        c.save()
        return pdf_path

    @staticmethod
    def generate_po_for_approved_request(
        db: Session,
        pr: PurchaseRequest,
        approver_name: str,
    ) -> PurchaseOrder:
        """
        Generates a single Purchase Order and PDF ONLY AFTER authorized human approval.
        Strictly enforces one PO per request (idempotent).
        """
        if pr.status != "APPROVED":
            raise POGenerationError(
                f"Cannot generate Purchase Order while request status is '{pr.status}'. Human approval is mandatory."
            )

        existing = db.query(PurchaseOrder).filter(PurchaseOrder.request_id == pr.id).first()
        if existing:
            if not os.path.exists(existing.pdf_path):
                vendor = db.query(Vendor).filter(Vendor.id == existing.vendor_id).first()
                if vendor:
                    POService._draw_pdf(existing, pr, vendor)
            return existing

        # Select recommended active quote, or highest-scoring active quote
        quote = None
        if pr.recommended_vendor_id:
            quote = (
                db.query(VendorQuote)
                .filter(
                    VendorQuote.request_id == pr.id,
                    VendorQuote.vendor_id == pr.recommended_vendor_id,
                    VendorQuote.vendor_status == "ACTIVE",
                )
                .first()
            )
        if not quote:
            quote = (
                db.query(VendorQuote)
                .filter(VendorQuote.request_id == pr.id, VendorQuote.vendor_status == "ACTIVE")
                .order_by(VendorQuote.total_score.desc())
                .first()
            )

        if quote:
            vendor = db.query(Vendor).filter(Vendor.id == quote.vendor_id).first()
            unit_price = Decimal(str(quote.unit_price))
            total_amount = Decimal(str(quote.total_price))
            delivery_days = int(quote.delivery_days)
        else:
            vendor = db.query(Vendor).filter(Vendor.status == "ACTIVE").order_by(Vendor.id.asc()).first()
            if not vendor:
                raise POGenerationError("No active vendor available to issue Purchase Order.")
            unit_price = Decimal(str(pr.estimated_unit_price))
            total_amount = unit_price * Decimal(int(pr.quantity or 1))
            delivery_days = int(vendor.standard_delivery_days)

        year = datetime.utcnow().year
        count = db.query(PurchaseOrder).count() + 1
        po_number = f"PO-{year}-{1000 + count}"
        while db.query(PurchaseOrder).filter(PurchaseOrder.po_number == po_number).first():
            count += 1
            po_number = f"PO-{year}-{1000 + count}"

        terms = (
            "1. SIMULATED PURCHASE ORDER: Issued strictly for ProcureFlow AI hackathon demonstration.\n"
            "2. No real financial transaction, payment, or external vendor commitment is created.\n"
            f"3. Delivery expected within {delivery_days} business days subject to standard inspection.\n"
            "4. Net-30 simulated invoice settlement upon delivery confirmation."
        )

        po = PurchaseOrder(
            po_number=po_number,
            request_id=pr.id,
            vendor_id=vendor.id,
            vendor_name=vendor.name,
            item_name=pr.item_name or vendor.base_product,
            quantity=int(pr.quantity),
            unit_price=unit_price,
            total_amount=total_amount,
            delivery_estimate_days=delivery_days,
            approver_name=approver_name,
            pdf_path="",
            status="ISSUED",
            terms_and_conditions=terms,
            watermark_text="SIMULATED — NOT A REAL PURCHASE ORDER",
            issued_at=datetime.utcnow(),
        )
        db.add(po)
        db.flush()

        pdf_path = POService._draw_pdf(po, pr, vendor)
        po.pdf_path = pdf_path
        pr.status = "PO_GENERATED"
        pr.updated_at = datetime.utcnow()

        audit_service.log(
            db=db,
            request_id=pr.id,
            event_type="PURCHASE_ORDER_GENERATED",
            actor="PurchaseOrderService",
            description=(
                f"Generated Purchase Order {po.po_number} for {vendor.name} "
                f"(Total: INR {total_amount:,.2f}) after approval by {approver_name}."
            ),
            metadata={
                "po_number": po.po_number,
                "vendor_name": vendor.name,
                "total_amount": str(total_amount),
                "approver_name": approver_name,
                "pdf_path": pdf_path,
            },
        )
        db.commit()
        db.refresh(po)
        return po


po_service = POService()
