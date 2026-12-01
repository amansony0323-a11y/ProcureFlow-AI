from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from app.models.models import AuditLog


class AuditService:
    @staticmethod
    def log(
        db: Session,
        event_type: str,
        actor: str,
        description: str,
        request_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        commit: bool = True,
    ) -> AuditLog:
        """
        Append-only audit event logging.
        Immutable trail for every workflow and system operation.
        """
        entry = AuditLog(
            request_id=request_id,
            event_type=event_type,
            actor=actor,
            description=description,
            metadata_json=metadata or {},
        )
        db.add(entry)
        if commit:
            db.commit()
            db.refresh(entry)
        else:
            db.flush()
        return entry


audit_service = AuditService()
