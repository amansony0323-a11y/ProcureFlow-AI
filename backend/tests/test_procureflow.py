import io
import os
from decimal import Decimal
import pymupdf


def _valid_payload(**overrides):
    base = {
        "title": "Engineering Laptops Q4",
        "item_name": "Enterprise Developer Laptop 16-inch",
        "description": "32GB RAM developer workstation",
        "quantity": 3,
        "department": "Engineering",
        "estimated_unit_price": "68000.00",
        "total_budget": "250000.00",
        "business_justification": "New engineer onboarding",
        "requester_name": "Ananya Sharma",
        "priority": "HIGH",
    }
    base.update(overrides)
    return base


def test_01_successful_request_submission_and_workflow(client):
    resp = client.post("/api/v1/requests?auto_process=true", json=_valid_payload())
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "PENDING_APPROVAL"
    assert Decimal(str(data["estimated_total_cost"])) == Decimal("204000.00")
    assert len(data["quotes"]) == 3
    recommended = [q for q in data["quotes"] if q["is_recommended"]]
    assert len(recommended) == 1


def test_02_missing_mandatory_field_routes_to_needs_info(client):
    resp = client.post(
        "/api/v1/requests?auto_process=true",
        json=_valid_payload(
            allow_incomplete=True,
            estimated_unit_price=None,
            total_budget=None,
        ),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "NEEDS_INFO"
    assert len(data["missing_fields"]) >= 2


def test_03_invalid_quantity_rejected(client):
    resp = client.post("/api/v1/requests", json=_valid_payload(quantity=0))
    assert resp.status_code == 422

    resp_neg = client.post("/api/v1/requests", json=_valid_payload(quantity=-5))
    assert resp_neg.status_code == 422


def test_04_invalid_monetary_value_rejected(client):
    resp = client.post("/api/v1/requests", json=_valid_payload(estimated_unit_price="-100"))
    assert resp.status_code == 422

    resp_zero = client.post("/api/v1/requests", json=_valid_payload(total_budget="0"))
    assert resp_zero.status_code == 422


def test_05_budget_exceeded_flagged_and_escalated(client):
    resp = client.post(
        "/api/v1/requests?auto_process=true",
        json=_valid_payload(quantity=5, estimated_unit_price="70000.00", total_budget="200000.00"),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "PENDING_APPROVAL"
    assert any("Budget Exceeded" in v for v in data["policy_violations"])
    assert len(data["escalation_reasons"]) >= 1


def test_06_duplicate_request_detected_and_logged(client):
    r1 = client.post("/api/v1/requests?auto_process=true", json=_valid_payload()).json()
    r2 = client.post("/api/v1/requests?auto_process=true", json=_valid_payload()).json()
    assert r2["duplicate_detected"] is True
    assert r2["duplicate_of_id"] == r1["id"]

    audits = client.get(f"/api/v1/requests/{r2['id']}/audit").json()
    assert any(a["event_type"] == "DUPLICATE_CHECK_COMPLETED" for a in audits)


def test_07_inactive_vendor_never_recommended(client):
    resp = client.post(
        "/api/v1/requests?auto_process=true",
        json=_valid_payload(simulation_type="INACTIVE_VENDOR"),
    )
    assert resp.status_code == 201
    data = resp.json()
    metro = next(q for q in data["quotes"] if q["vendor_name"] == "Metro Business Systems")
    assert metro["vendor_status"] == "INACTIVE"
    assert metro["is_recommended"] is False
    assert float(metro["total_score"]) == 0.0


def test_08_vendor_timeout_recovers_with_bounded_retries(client):
    resp = client.post(
        "/api/v1/requests?auto_process=true",
        json=_valid_payload(simulation_type="TIMEOUT"),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "PENDING_APPROVAL"
    audits = client.get(f"/api/v1/requests/{data['id']}/audit").json()
    events = {a["event_type"] for a in audits}
    assert "VENDOR_FAILURE" in events
    assert "RETRY_ATTEMPTED" in events


def test_09_persistent_timeout_moves_to_failed_and_manual_retry_recovers(client):
    resp = client.post(
        "/api/v1/requests?auto_process=true",
        json=_valid_payload(simulation_type="TIMEOUT_FAIL"),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "FAILED"

    retry_resp = client.post(f"/api/v1/requests/{data['id']}/retry")
    assert retry_resp.status_code == 200
    retried = retry_resp.json()
    assert retried["status"] == "PENDING_APPROVAL"
    assert len(retried["quotes"]) == 3


def test_10_incomplete_vendor_quotation_rejected_safely(client):
    resp = client.post(
        "/api/v1/requests?auto_process=true",
        json=_valid_payload(simulation_type="INCOMPLETE_QUOTE"),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "PENDING_APPROVAL"
    assert len(data["quotes"]) == 2
    assert any("Incomplete quotation" in w for w in data["policy_warnings"])


def test_11_approval_required_before_po(client):
    pr = client.post("/api/v1/requests?auto_process=true", json=_valid_payload(quantity=1, total_budget="100000")).json()
    assert pr["status"] == "PENDING_APPROVAL"
    assert pr["purchase_order"] is None


def test_12_unauthorized_approval_rejected(client):
    pr = client.post("/api/v1/requests?auto_process=true", json=_valid_payload(quantity=1, total_budget="100000")).json()
    resp = client.post(
        f"/api/v1/requests/{pr['id']}/approval",
        headers={"X-Demo-Role": "REQUESTER"},
        json={
            "approver_name": "Ananya Sharma",
            "approver_role": "REQUESTER",
            "decision": "APPROVED",
            "comments": "Trying to self-approve",
        },
    )
    assert resp.status_code == 403


def test_13_rejected_request_with_written_reason(client):
    pr = client.post("/api/v1/requests?auto_process=true", json=_valid_payload(quantity=1, total_budget="100000")).json()
    resp = client.post(
        f"/api/v1/requests/{pr['id']}/approval",
        headers={"X-Demo-Role": "PROCUREMENT_MANAGER"},
        json={
            "approver_name": "Vikram Mehta",
            "approver_role": "PROCUREMENT_MANAGER",
            "decision": "REJECTED",
            "comments": "Freeze on hardware purchases this month.",
        },
    )
    assert resp.status_code == 200
    updated = resp.json()["request"]
    assert updated["status"] == "REJECTED"
    assert updated["purchase_order"] is None


def test_14_po_generation_after_authorized_approval(client):
    # Total = 3 * 68,000 = 204,000 (> 200,000 admin threshold -> requires ADMIN)
    pr = client.post("/api/v1/requests?auto_process=true", json=_valid_payload()).json()
    resp = client.post(
        f"/api/v1/requests/{pr['id']}/approval",
        headers={"X-Demo-Role": "ADMIN"},
        json={
            "approver_name": "Priya Nair",
            "approver_role": "ADMIN",
            "decision": "APPROVED",
            "comments": "Approved for engineering onboarding.",
        },
    )
    assert resp.status_code == 200
    updated = resp.json()["request"]
    assert updated["status"] == "PO_GENERATED"
    assert updated["purchase_order"] is not None
    assert updated["purchase_order"]["po_number"].startswith("PO-")


def test_15_no_po_before_approval(client):
    pr = client.post("/api/v1/requests?auto_process=true", json=_valid_payload(quantity=1, total_budget="100000")).json()
    po_resp = client.get(f"/api/v1/requests/{pr['id']}/purchase-order")
    assert po_resp.status_code == 404


def test_16_no_duplicate_po_after_retry(client):
    pr = client.post("/api/v1/requests?auto_process=true", json=_valid_payload(quantity=1, total_budget="100000")).json()
    client.post(
        f"/api/v1/requests/{pr['id']}/approval",
        headers={"X-Demo-Role": "PROCUREMENT_MANAGER"},
        json={
            "approver_name": "Vikram Mehta",
            "approver_role": "PROCUREMENT_MANAGER",
            "decision": "APPROVED",
            "comments": "Approved cleanly.",
        },
    )
    retry_resp = client.post(f"/api/v1/requests/{pr['id']}/retry")
    assert retry_resp.status_code == 200
    assert retry_resp.json()["status"] == "PO_GENERATED"
    pos = client.get("/api/v1/purchase-orders").json()
    matching = [p for p in pos if p["request_id"] == pr["id"]]
    assert len(matching) == 1


def test_17_audit_event_creation_and_search(client):
    pr = client.post("/api/v1/requests?auto_process=true", json=_valid_payload(quantity=1, total_budget="100000")).json()
    audit_list = client.get(f"/api/v1/requests/{pr['id']}/audit").json()
    event_types = {a["event_type"] for a in audit_list}
    assert "REQUEST_SUBMITTED" in event_types
    assert "VALIDATION_COMPLETED" in event_types
    assert "DUPLICATE_CHECK_COMPLETED" in event_types
    assert "POLICY_CHECK_COMPLETED" in event_types
    assert "VENDOR_QUOTATION_RECEIVED" in event_types
    assert "APPROVAL_REQUESTED" in event_types


def test_18_pdf_generation_and_download(client):
    pr = client.post("/api/v1/requests?auto_process=true", json=_valid_payload(quantity=1, total_budget="100000")).json()
    app_resp = client.post(
        f"/api/v1/requests/{pr['id']}/approval",
        headers={"X-Demo-Role": "PROCUREMENT_MANAGER"},
        json={
            "approver_name": "Vikram Mehta",
            "approver_role": "PROCUREMENT_MANAGER",
            "decision": "APPROVED",
            "comments": "Approved for immediate issuance.",
        },
    )
    po = app_resp.json()["request"]["purchase_order"]
    assert os.path.exists(po["pdf_path"])

    pdf_dl = client.get(f"/api/v1/purchase-orders/{po['id']}/pdf")
    assert pdf_dl.status_code == 200
    assert pdf_dl.headers["content-type"] == "application/pdf"
    assert pdf_dl.content[:4] == b"%PDF"

    # Extract text from generated PDF to confirm simulated disclaimer is rendered
    doc = pymupdf.open(stream=pdf_dl.content, filetype="pdf")
    pdf_text = "\n".join(page.get_text() for page in doc)
    assert "SIMULATED" in pdf_text
    assert po["po_number"] in pdf_text


def test_19_invalid_upload_type_rejected(client):
    resp = client.post(
        "/api/v1/documents/extract",
        files={"file": ("malware.exe", io.BytesIO(b"MZ..."), "application/octet-stream")},
    )
    assert resp.status_code == 400
    assert "Unsupported file type" in resp.json()["detail"]


def test_20_dashboard_metrics_reflect_real_data(client):
    empty_metrics = client.get("/api/v1/dashboard/metrics").json()
    assert empty_metrics["total_requests"] == 0

    seed_resp = client.post("/api/v1/demo/seed?force=true")
    assert seed_resp.status_code == 200

    metrics = client.get("/api/v1/dashboard/metrics").json()
    assert metrics["total_requests"] == 6
    assert metrics["completed_pos"] >= 1
    assert metrics["exceptions_detected"] >= 2
    assert metrics["duplicates_prevented"] >= 1
    assert metrics["vendor_failures_recovered"] >= 1


def test_21_document_extraction_fallback_txt_and_missing_fields(client):
    txt_content = b"Request Title: Monitor Refresh\nItem Name: 4K Display\nQuantity: 4\nDepartment: Marketing\nRequester Name: Sneha\n"
    resp = client.post(
        "/api/v1/documents/extract",
        files={"file": ("request.txt", io.BytesIO(txt_content), "text/plain")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["extraction_source"] == "RULE_BASED_FALLBACK"
    assert data["extracted_fields"]["quantity"] == 4
    assert "estimated_unit_price" in data["missing_fields"]
    assert "total_budget" in data["missing_fields"]


def test_22_suspicious_quote_flagged(client):
    resp = client.post(
        "/api/v1/requests?auto_process=true",
        json=_valid_payload(simulation_type="SUSPICIOUS_QUOTE", quantity=2, estimated_unit_price="35000.00", total_budget="100000.00"),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert any(q["is_flagged_suspicious"] for q in data["quotes"])
    assert any("Suspicious" in r for r in data["escalation_reasons"])
