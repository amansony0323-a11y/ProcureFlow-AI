from fastapi import Header, HTTPException, status
from typing import Optional

VALID_ROLES = {"REQUESTER", "PROCUREMENT_MANAGER", "ADMIN"}
APPROVER_ROLES = {"PROCUREMENT_MANAGER", "ADMIN"}


def normalize_role(role: Optional[str]) -> str:
    if not role:
        return "REQUESTER"
    upper = role.strip().upper().replace(" ", "_")
    if upper == "ADMINISTRATOR":
        upper = "ADMIN"
    if upper not in VALID_ROLES:
        return "REQUESTER"
    return upper


def require_approver_role(
    header_role: Optional[str] = Header(default=None, alias="X-Demo-Role"),
    body_role: Optional[str] = None,
) -> str:
    """
    Enforce backend authorization for procurement approvals.
    Only PROCUREMENT_MANAGER or ADMIN can approve/reject procurement requests.
    AI is never permitted to approve a request.
    """
    effective_role = normalize_role(header_role or body_role)
    if effective_role not in APPROVER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Role '{effective_role}' is not authorized to perform approval decisions. "
                "Only PROCUREMENT_MANAGER or ADMIN roles are authorized."
            ),
        )
    return effective_role
