from typing import Dict, Any
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.models import PolicySetting
from app.schemas.schemas import PolicySettingsPayload


DEFAULT_POLICY_CONFIG: Dict[str, Any] = {
    "approval_threshold_manager": settings.APPROVAL_THRESHOLD_MANAGER,
    "approval_threshold_admin": settings.APPROVAL_THRESHOLD_ADMIN,
    "manual_processing_time_hours": settings.MANUAL_PROCESSING_TIME_HOURS,
    "suspicious_price_deviation_high": settings.SUSPICIOUS_PRICE_DEVIATION_HIGH,
    "suspicious_price_deviation_low": settings.SUSPICIOUS_PRICE_DEVIATION_LOW,
    "duplicate_action": settings.DUPLICATE_ACTION,
    "max_vendor_retries": settings.MAX_VENDOR_RETRIES,
    "department_budgets": dict(settings.DEPARTMENT_BUDGETS),
    "active_failure_simulation": None,
}


class SettingsService:
    POLICY_KEY = "procurement_policy_config"

    @staticmethod
    def get_policy_config(db: Session) -> Dict[str, Any]:
        record = db.query(PolicySetting).filter(PolicySetting.key == SettingsService.POLICY_KEY).first()
        merged = dict(DEFAULT_POLICY_CONFIG)
        if record and isinstance(record.value_json, dict):
            merged.update(record.value_json)
        return merged

    @staticmethod
    def update_policy_config(db: Session, payload: PolicySettingsPayload) -> Dict[str, Any]:
        data = payload.model_dump()
        record = db.query(PolicySetting).filter(PolicySetting.key == SettingsService.POLICY_KEY).first()
        if record:
            record.value_json = data
        else:
            record = PolicySetting(key=SettingsService.POLICY_KEY, value_json=data)
            db.add(record)
        db.commit()
        db.refresh(record)
        return record.value_json


settings_service = SettingsService()
