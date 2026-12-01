import json
import re
from datetime import datetime
from typing import Dict, Any, Optional, List
import google.generativeai as genai

from app.core.config import settings


EXTRACTION_PROMPT = """You are a procurement document extraction assistant.
Extract ONLY facts explicitly stated in the purchase request document below.
CRITICAL RULES:
1. NEVER invent, guess, or estimate missing financial numbers (quantity, estimated_unit_price, total_budget) or departments.
2. If any field is not explicitly present in the text, set its value to null.
3. Return ONLY valid JSON matching this exact schema:
{
  "title": string or null,
  "item_name": string or null,
  "description": string or null,
  "quantity": integer or null,
  "department": string or null,
  "estimated_unit_price": number or null,
  "total_budget": number or null,
  "required_delivery_date": "YYYY-MM-DD" or null,
  "business_justification": string or null,
  "requester_name": string or null,
  "priority": "LOW" | "MEDIUM" | "HIGH" | "URGENT" | null,
  "ai_summary": string
}

DOCUMENT TEXT:
"""


def _parse_money(raw: Optional[str]) -> Optional[float]:
    if not raw:
        return None
    cleaned = re.sub(r"[^\d.]", "", raw.replace(",", ""))
    if not cleaned:
        return None
    try:
        val = float(cleaned)
        return val if val > 0 else None
    except ValueError:
        return None


def _parse_date(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    raw = raw.strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y", "%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(raw, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


class GeminiService:
    @staticmethod
    def is_configured() -> bool:
        return bool(settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip())

    @staticmethod
    def _fallback_extract(text: str) -> Dict[str, Any]:
        """
        Clearly labeled deterministic rule-based extraction fallback when
        GEMINI_API_KEY is missing or the Gemini model is unavailable.
        Never invents missing financial values.
        """
        def find_field(patterns: List[str]) -> Optional[str]:
            for pat in patterns:
                m = re.search(pat, text, flags=re.IGNORECASE | re.MULTILINE)
                if m:
                    val = m.group(1).strip()
                    if val and val.lower() not in {"n/a", "na", "none", "tbd", "unknown", "-", "missing"}:
                        return val
            return None

        title = find_field([r"(?:Request Title|Title|Subject)\s*[:\-]\s*(.+)"])
        item_name = find_field([r"(?:Item Name|Item|Product Name|Product|Equipment)\s*[:\-]\s*(.+)"])
        description = find_field([r"(?:Description|Specifications|Specs|Details)\s*[:\-]\s*(.+)"])
        qty_raw = find_field([r"(?:Quantity|Qty|Units)\s*[:\-]\s*(\d+)"])
        department = find_field([r"(?:Department|Dept|Cost Center)\s*[:\-]\s*(.+)"])
        unit_price_raw = find_field([r"(?:Estimated Unit Price|Unit Price|Price Per Unit)\s*[:\-]\s*([^\n]+)"])
        budget_raw = find_field([r"(?:Total Budget|Approved Budget|Budget)\s*[:\-]\s*([^\n]+)"])
        delivery_raw = find_field([r"(?:Required Delivery Date|Delivery Date|Needed By|Due Date)\s*[:\-]\s*([^\n]+)"])
        justification = find_field([r"(?:Business Justification|Justification|Reason|Purpose)\s*[:\-]\s*(.+)"])
        requester = find_field([r"(?:Requester Name|Requester|Requested By|Submitted By)\s*[:\-]\s*(.+)"])
        priority_raw = find_field([r"(?:Priority|Urgency)\s*[:\-]\s*(LOW|MEDIUM|HIGH|URGENT)"])

        quantity = int(qty_raw) if qty_raw and qty_raw.isdigit() and int(qty_raw) > 0 else None
        unit_price = _parse_money(unit_price_raw)
        total_budget = _parse_money(budget_raw)
        delivery_date = _parse_date(delivery_raw)
        priority = priority_raw.upper() if priority_raw else "MEDIUM"

        if not title and item_name:
            title = f"Purchase Request: {item_name}"

        extracted = {
            "title": title,
            "item_name": item_name,
            "description": description,
            "quantity": quantity,
            "department": department,
            "estimated_unit_price": unit_price,
            "total_budget": total_budget,
            "required_delivery_date": delivery_date,
            "business_justification": justification,
            "requester_name": requester,
            "priority": priority,
            "ai_summary": (
                "Extracted using deterministic Rule-Based Fallback (Gemini API key not configured or unavailable). "
                "Verify all highlighted fields before submitting."
            ),
        }
        return extracted

    @staticmethod
    def extract_purchase_request(text: str) -> Dict[str, Any]:
        """
        Extract structured purchase request fields from raw document text.
        Returns extracted_fields, missing_fields, extraction_source, and raw_response.
        """
        extracted: Optional[Dict[str, Any]] = None
        source = "RULE_BASED_FALLBACK"
        raw_response = ""

        if GeminiService.is_configured():
            try:
                genai.configure(api_key=settings.GEMINI_API_KEY)
                model = genai.GenerativeModel(settings.GEMINI_MODEL)
                response = model.generate_content(
                    EXTRACTION_PROMPT + text[:15000],
                    generation_config={"response_mime_type": "application/json"},
                )
                raw_response = (response.text or "").strip()
                cleaned = raw_response
                if cleaned.startswith("```"):
                    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL).strip()
                parsed = json.loads(cleaned)
                if isinstance(parsed, dict):
                    extracted = parsed
                    source = "GEMINI_AI"
            except Exception as exc:
                raw_response = f"Gemini fallback triggered: {exc}"
                extracted = None

        if extracted is None:
            extracted = GeminiService._fallback_extract(text)
            if not raw_response:
                raw_response = "GEMINI_API_KEY not configured; used RULE_BASED_FALLBACK."

        # Sanitize and identify missing mandatory fields without inventing data
        mandatory_keys = [
            "title",
            "item_name",
            "quantity",
            "department",
            "estimated_unit_price",
            "total_budget",
            "requester_name",
        ]
        missing_fields: List[str] = []
        for k in mandatory_keys:
            val = extracted.get(k)
            if val is None or (isinstance(val, str) and not val.strip()):
                missing_fields.append(k)
            elif k in {"quantity", "estimated_unit_price", "total_budget"}:
                try:
                    if float(val) <= 0:
                        missing_fields.append(k)
                        extracted[k] = None
                except (TypeError, ValueError):
                    missing_fields.append(k)
                    extracted[k] = None

        if not extracted.get("business_justification"):
            missing_fields.append("business_justification")

        return {
            "fields": extracted,
            "missing_fields": missing_fields,
            "extraction_source": source,
            "raw_ai_response": raw_response,
        }

    @staticmethod
    def generate_recommendation_explanation(
        item_name: str,
        recommended_vendor: str,
        total_amount: str,
        policy_violations: List[str],
        escalations: List[str],
    ) -> str:
        """
        Generates a human-readable procurement summary for the Approval Inbox.
        AI provides explanation only; never makes approval or financial decisions.
        """
        if GeminiService.is_configured():
            try:
                genai.configure(api_key=settings.GEMINI_API_KEY)
                model = genai.GenerativeModel(settings.GEMINI_MODEL)
                prompt = (
                    f"Summarize this procurement decision in 2 concise sentences for a human approver. "
                    f"Item: {item_name}. Recommended Vendor: {recommended_vendor}. Total: INR {total_amount}. "
                    f"Policy violations: {policy_violations}. Escalations: {escalations}. "
                    "Do not approve or reject; only summarize risks and trade-offs."
                )
                resp = model.generate_content(prompt)
                if resp.text and resp.text.strip():
                    return resp.text.strip()
            except Exception:
                pass

        if policy_violations or escalations:
            issues = "; ".join(escalations or policy_violations)
            return (
                f"Deterministic policy engine recommends {recommended_vendor} (INR {total_amount}) for {item_name}, "
                f"but human review is required due to: {issues}"
            )
        return (
            f"All deterministic policy and duplicate checks passed for {item_name}. "
            f"{recommended_vendor} offers the highest composite value score at INR {total_amount} and is ready for human approval."
        )


gemini_service = GeminiService()
